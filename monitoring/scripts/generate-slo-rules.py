#!/usr/bin/env python3
"""
Generate Prometheus SLO recording rules from environment configuration.

This script reads SLO targets from .env.slo and generates Prometheus
recording rules dynamically. This allows SLO adjustments without modifying
YAML files directly.

Usage:
    python3 generate-slo-rules.py [--output-file path/to/output.yml]

Environment Variables (.env.slo):
    SLO_AVAILABILITY_TARGET: Availability target (e.g., 0.999)
    SLO_LATENCY_TARGET: Latency compliance target (e.g., 0.95)
    SLO_LATENCY_P95_MS: P95 latency limit in milliseconds
    SLO_DURABILITY_TARGET: Durability target (e.g., 0.9999)
"""

import os
import sys
from pathlib import Path
from datetime import datetime
import subprocess

class SLOGenerator:
    def __init__(self, env_file=None):
        """Initialize SLO generator and load configuration."""
        self.env_file = env_file or ".env.slo"
        self.config = self._load_config()
        self.rules = {"groups": []}
        
    def _load_config(self):
        """Load SLO configuration from .env.slo file."""
        config = {}
        
        if not os.path.exists(self.env_file):
            raise FileNotFoundError(f"Configuration file not found: {self.env_file}")
            
        with open(self.env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                if '=' in line:
                    key, value = line.split('=', 1)
                    config[key.strip()] = value.strip()
                    
        return config
        
    def _get_value(self, key, default=None, dtype=float):
        """Get configuration value with type conversion."""
        value = self.config.get(key, default)
        if value is None:
            return None
        try:
            return dtype(value)
        except (ValueError, TypeError) as e:
            print(f"Warning: Failed to convert {key}={value} to {dtype}: {e}", file=sys.stderr)
            return default
            
    def generate_rules(self):
        """Generate all SLO recording rules."""
        print("[SLO Generator] Generating SLO recording rules...", file=sys.stderr)
        
        # Generate configurable SLO rules
        self._generate_configurable_slo_rules()
        
        # Generate alert threshold rules
        self._generate_alert_threshold_rules()
        
        print(f"[SLO Generator] Generated {len(self.rules['groups'])} rule groups", file=sys.stderr)
        
    def _generate_configurable_slo_rules(self):
        """Generate recording rules with configurable SLO targets."""
        
        availability_target = self._get_value('SLO_AVAILABILITY_TARGET', 0.999)
        latency_target = self._get_value('SLO_LATENCY_TARGET', 0.95)
        latency_p95_ms = self._get_value('SLO_LATENCY_P95_MS', 250, int)
        durability_target = self._get_value('SLO_DURABILITY_TARGET', 0.9999)
        node_availability_target = self._get_value('SLO_CLUSTER_NODE_AVAILABILITY_TARGET', 0.95)
        replication_lag_target_ms = self._get_value('SLO_CLUSTER_REPLICATION_LAG_TARGET_MS', 1000, int)
        
        # Calculate error budgets (as percentage)
        availability_error_budget = (1 - availability_target) * 100
        latency_error_budget = (1 - latency_target) * 100
        durability_error_budget = (1 - durability_target) * 100
        
        rules_group = {
            "name": "configurable_slo_targets",
            "interval": "30s",
            "rules": [
                # SLO Target Definitions (as recording rules for queryability)
                {
                    "record": "slo:config:availability:target",
                    "expr": f"{availability_target}",
                    "labels": {
                        "slo_component": "availability",
                        "config_version": datetime.now().strftime("%Y-%m-%d")
                    }
                },
                {
                    "record": "slo:config:latency:target",
                    "expr": f"{latency_target}",
                    "labels": {
                        "slo_component": "latency",
                        "config_version": datetime.now().strftime("%Y-%m-%d")
                    }
                },
                {
                    "record": "slo:config:latency:p95_ms",
                    "expr": f"{latency_p95_ms}",
                    "labels": {
                        "slo_component": "latency",
                        "metric": "p95_threshold_ms"
                    }
                },
                {
                    "record": "slo:config:durability:target",
                    "expr": f"{durability_target}",
                    "labels": {
                        "slo_component": "durability",
                        "config_version": datetime.now().strftime("%Y-%m-%d")
                    }
                },
                {
                    "record": "slo:config:cluster:node_availability:target",
                    "expr": f"{node_availability_target}",
                    "labels": {
                        "slo_component": "cluster",
                        "metric": "node_availability"
                    }
                },
                # Dynamic Availability Calculation (using configured target)
                {
                    "record": "slo:app:availability:ratio_dynamic",
                    "expr": "sum(rate(app_publish_success_total[5m])) / (sum(rate(app_publish_success_total[5m])) + sum(rate(app_publish_error_total[5m])))",
                    "labels": {
                        "slo_component": "availability",
                        "slo_target_configured": f"{availability_target}"
                    }
                },
                # Dynamic Latency Calculation
                {
                    "record": "slo:app:latency:compliance_dynamic",
                    "expr": f"sum(rate(app_e2e_latency_bucket{{le=\"{latency_p95_ms}\"}}[5m])) / sum(rate(app_e2e_latency_count[5m]))",
                    "labels": {
                        "slo_component": "latency",
                        "slo_target_configured": f"{latency_target}",
                        "p95_threshold_configured": f"{latency_p95_ms}ms"
                    }
                },
                # Error Budget Calculations (dynamic based on target)
                {
                    "record": "slo:app:availability:error_budget_percentage",
                    "expr": f"{availability_error_budget}",
                    "labels": {
                        "slo_component": "availability",
                        "budget_type": "percentage"
                    }
                },
                {
                    "record": "slo:app:latency:error_budget_percentage",
                    "expr": f"{latency_error_budget}",
                    "labels": {
                        "slo_component": "latency",
                        "budget_type": "percentage"
                    }
                },
                {
                    "record": "slo:durability:error_budget_percentage",
                    "expr": f"{durability_error_budget}",
                    "labels": {
                        "slo_component": "durability",
                        "budget_type": "percentage"
                    }
                },
                # Configuration Summary (for debugging)
                {
                    "record": "slo:config:summary",
                    "expr": "vector(1)",
                    "labels": {
                        "availability_target": f"{availability_target}",
                        "latency_target": f"{latency_target}",
                        "latency_p95_ms": f"{latency_p95_ms}",
                        "durability_target": f"{durability_target}",
                        "generated_at": datetime.now().isoformat()
                    }
                }
            ]
        }
        
        self.rules["groups"].append(rules_group)
        print(f"[SLO Generator] ✓ Generated {len(rules_group['rules'])} configurable SLO rules", file=sys.stderr)
        
    def _generate_alert_threshold_rules(self):
        """Generate alert threshold definitions."""
        
        fast_burn_threshold = self._get_value('SLO_FAST_BURN_THRESHOLD', 5.0)
        slow_burn_threshold = self._get_value('SLO_SLOW_BURN_THRESHOLD', 2.0)
        budget_exhaustion_threshold = self._get_value('SLO_BUDGET_EXHAUSTION_THRESHOLD_HOURS', 1.0)
        
        rules_group = {
            "name": "configurable_alert_thresholds",
            "interval": "30s",
            "rules": [
                # Alert Threshold Definitions
                {
                    "record": "slo:alert:threshold:fast_burn",
                    "expr": f"{fast_burn_threshold}",
                    "labels": {
                        "alert_type": "fast_burn",
                        "metric": "threshold_value"
                    }
                },
                {
                    "record": "slo:alert:threshold:slow_burn",
                    "expr": f"{slow_burn_threshold}",
                    "labels": {
                        "alert_type": "slow_burn",
                        "metric": "threshold_value"
                    }
                },
                {
                    "record": "slo:alert:threshold:budget_exhaustion",
                    "expr": f"{budget_exhaustion_threshold}",
                    "labels": {
                        "alert_type": "budget_exhaustion",
                        "metric": "threshold_hours"
                    }
                },
                # Dynamic Alert Trigger Rules (using configured thresholds)
                {
                    "record": "slo:alert:availability_fast_burn_dynamic",
                    "expr": f"slo:app:availability:burn_rate_5m > {fast_burn_threshold}",
                    "labels": {
                        "alert_component": "availability",
                        "threshold_configured": f"{fast_burn_threshold}"
                    }
                },
                {
                    "record": "slo:alert:latency_fast_burn_dynamic",
                    "expr": f"slo:app:latency:burn_rate_5m > {fast_burn_threshold}",
                    "labels": {
                        "alert_component": "latency",
                        "threshold_configured": f"{fast_burn_threshold}"
                    }
                }
            ]
        }
        
        self.rules["groups"].append(rules_group)
        print(f"[SLO Generator] ✓ Generated {len(rules_group['rules'])} alert threshold rules", file=sys.stderr)
        
    def save_rules(self, output_file=None):
        """Save generated rules to YAML file."""
        output_file = output_file or "monitoring/prometheus/recording_rules/slo_generated.yml"
        
        # Create output directory if it doesn't exist
        Path(output_file).parent.mkdir(parents=True, exist_ok=True)
        
        # Write rules using simple YAML formatting
        with open(output_file, 'w') as f:
            f.write("# Generated SLO Recording Rules\n")
            f.write(f"# Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("# DO NOT EDIT - Generated by generate-slo-rules.py\n\n")
            f.write("groups:\n")
            
            for group in self.rules["groups"]:
                f.write(f"  - name: {group['name']}\n")
                f.write(f"    interval: {group['interval']}\n")
                f.write("    rules:\n")
                
                for rule in group["rules"]:
                    f.write(f"      - record: {rule['record']}\n")
                    f.write(f"        expr: '{rule['expr']}'\n")
                    if "labels" in rule:
                        f.write("        labels:\n")
                        for key, value in rule["labels"].items():
                            f.write(f"          {key}: \"{value}\"\n")
                    f.write("\n")
            
        print(f"[SLO Generator] ✓ Saved rules to {output_file}", file=sys.stderr)
        return output_file
        
    def validate_rules(self, output_file):
        """Validate generated rules using Prometheus promtool."""
        print(f"[SLO Generator] Validating generated rules with promtool...", file=sys.stderr)
        
        try:
            result = subprocess.run(
                [
                    "docker", "run", "--rm",
                    "--entrypoint", "promtool",
                    "-v", f"{Path(output_file).parent}:/etc/prometheus",
                    "prom/prometheus:latest",
                    "check", "rules",
                    f"/etc/prometheus/{Path(output_file).name}"
                ],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                print(f"[SLO Generator] ✓ Validation passed", file=sys.stderr)
                print(result.stdout, file=sys.stderr)
                return True
            else:
                print(f"[SLO Generator] ✗ Validation failed", file=sys.stderr)
                print(result.stderr, file=sys.stderr)
                return False
                
        except subprocess.TimeoutExpired:
            print("[SLO Generator] ⚠ Validation timed out", file=sys.stderr)
            return False
        except Exception as e:
            print(f"[SLO Generator] ⚠ Validation error: {e}", file=sys.stderr)
            return False

def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Generate Prometheus SLO recording rules from configuration"
    )
    parser.add_argument(
        "--env-file",
        default=".env.slo",
        help="Path to SLO configuration file (default: .env.slo)"
    )
    parser.add_argument(
        "--output-file",
        default="monitoring/prometheus/recording_rules/slo_generated.yml",
        help="Output file for generated rules"
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate rules with promtool after generation"
    )
    parser.add_argument(
        "--no-docker",
        action="store_true",
        help="Skip Docker validation (promtool not available)"
    )
    
    args = parser.parse_args()
    
    try:
        print("\n" + "="*70, file=sys.stderr)
        print("SLO Recording Rules Generator", file=sys.stderr)
        print("="*70, file=sys.stderr)
        
        # Load configuration
        generator = SLOGenerator(env_file=args.env_file)
        print(f"[SLO Generator] Loaded configuration from {args.env_file}", file=sys.stderr)
        
        # Generate rules
        generator.generate_rules()
        
        # Save rules
        output_file = generator.save_rules(args.output_file)
        
        # Validate rules
        if args.validate and not args.no_docker:
            success = generator.validate_rules(output_file)
            sys.exit(0 if success else 1)
        else:
            print(f"\n✅ SLO recording rules generated successfully!", file=sys.stderr)
            print(f"📍 Output: {output_file}", file=sys.stderr)
            print(f"📋 Next: Include in monitoring/prometheus/prometheus.yml rule_files", file=sys.stderr)
            print("="*70 + "\n", file=sys.stderr)
            
    except Exception as e:
        print(f"\n❌ Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
