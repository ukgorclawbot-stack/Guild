#!/usr/bin/env python3
"""
Phase 3.10 Prometheus Scrape Validation

Tests that Prometheus can successfully scrape metrics from the omnidirectional
metrics server and that all expected metrics are present with proper formatting.

Usage:
    python scripts/validate_prometheus_scrape.py [--verbose]
"""

import argparse
import logging
import sys
import time
from pathlib import Path
from typing import Dict, List, Set, Optional
from urllib.request import urlopen
from urllib.error import URLError

# Setup path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='[%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)


# Expected metrics from omnidirectional infrastructure
EXPECTED_METRICS = {
    # Lane C: Work Packet Events
    'work_packet_events_total': 'counter',
    
    # Lane C: Incident Pattern Detection
    'incident_patterns_detected_total': 'counter',
    'incident_patterns_critical_total': 'counter',
    'incident_pattern_severity_score': 'gauge',
    
    # Lane D: Flywheel Orchestration
    'flywheel_cycles_completed_total': 'counter',
    'flywheel_effectiveness_score': 'gauge',
    
    # Lane B: Policy Orchestrator Routing
    'routing_confidence': 'histogram',
}


class MetricsValidator:
    """Validates metrics endpoint and Prometheus scraping"""
    
    def __init__(self, endpoint: str = 'http://localhost:8000/metrics', timeout: int = 5):
        self.endpoint = endpoint
        self.timeout = timeout
        self.metrics: Dict[str, str] = {}
        self.errors: List[str] = []
        
    def fetch_metrics(self) -> bool:
        """Fetch metrics from endpoint"""
        logger.info(f"Fetching metrics from {self.endpoint}")
        
        try:
            response = urlopen(self.endpoint, timeout=self.timeout)
            content = response.read().decode('utf-8')
            self.metrics_content = content
            logger.info(f"✅ Retrieved {len(content)} bytes of metrics")
            return True
            
        except URLError as e:
            error_msg = f"Failed to connect to metrics endpoint: {e}"
            logger.error(f"❌ {error_msg}")
            self.errors.append(error_msg)
            return False
        except Exception as e:
            error_msg = f"Unexpected error fetching metrics: {e}"
            logger.error(f"❌ {error_msg}")
            self.errors.append(error_msg)
            return False
    
    def validate_format(self) -> bool:
        """Validate metrics format is valid Prometheus exposition"""
        logger.info("Validating metrics format...")
        
        lines = self.metrics_content.split('\n')
        help_count = 0
        type_count = 0
        value_count = 0
        
        for line in lines:
            if line.startswith('# HELP '):
                help_count += 1
            elif line.startswith('# TYPE '):
                type_count += 1
            elif line and not line.startswith('#'):
                value_count += 1
        
        logger.info(f"  - HELP lines: {help_count}")
        logger.info(f"  - TYPE lines: {type_count}")
        logger.info(f"  - Metric values: {value_count}")
        
        if help_count == 0 and type_count == 0:
            error_msg = "No HELP or TYPE lines found - metrics may not be in Prometheus format"
            logger.error(f"❌ {error_msg}")
            self.errors.append(error_msg)
            return False
        
        logger.info("✅ Metrics format appears valid")
        return True
    
    def validate_expected_metrics(self) -> bool:
        """Check that expected metrics are present"""
        logger.info("Validating expected metrics...")
        
        found_metrics: Set[str] = set()
        
        for line in self.metrics_content.split('\n'):
            if line.startswith('# TYPE '):
                # Extract metric name: "# TYPE metric_name metric_type"
                parts = line.split()
                if len(parts) >= 3:
                    metric_name = parts[2]
                    found_metrics.add(metric_name)
        
        missing_metrics = set(EXPECTED_METRICS.keys()) - found_metrics
        extra_metrics = found_metrics - set(EXPECTED_METRICS.keys())
        
        if missing_metrics:
            error_msg = f"Missing expected metrics: {', '.join(sorted(missing_metrics))}"
            logger.warning(f"⚠️  {error_msg}")
            self.errors.append(error_msg)
        else:
            logger.info(f"✅ All {len(EXPECTED_METRICS)} expected metrics present")
        
        if extra_metrics:
            logger.info(f"ℹ️  Found {len(extra_metrics)} additional metrics")
            for metric in sorted(extra_metrics)[:5]:  # Show first 5
                logger.debug(f"   - {metric}")
        
        return len(missing_metrics) == 0
    
    def validate_metrics_have_values(self) -> bool:
        """Ensure metrics have actual values"""
        logger.info("Validating metrics have values...")
        
        metrics_with_values = 0
        
        for line in self.metrics_content.split('\n'):
            # Skip comments and empty lines
            if not line or line.startswith('#'):
                continue
            
            # Check if line has a numeric value
            if '{' in line or ' ' in line:
                try:
                    # Try to parse metric line
                    if ' ' in line:
                        parts = line.rsplit(' ', 1)
                        if len(parts) == 2:
                            try:
                                float(parts[1])  # Try to parse value as number
                                metrics_with_values += 1
                            except ValueError:
                                pass
                except Exception:
                    pass
        
        logger.info(f"  - Metrics with values: {metrics_with_values}")
        
        if metrics_with_values == 0:
            error_msg = "No metrics with numeric values found"
            logger.warning(f"⚠️  {error_msg}")
            self.errors.append(error_msg)
            return False
        
        logger.info(f"✅ Found {metrics_with_values} metrics with values")
        return True
    
    def generate_report(self) -> Dict[str, any]:
        """Generate validation report"""
        return {
            'timestamp': time.time(),
            'endpoint': self.endpoint,
            'success': len(self.errors) == 0,
            'errors': self.errors,
            'metrics_byte_count': len(self.metrics_content) if hasattr(self, 'metrics_content') else 0,
            'expected_metrics': EXPECTED_METRICS,
        }


def main():
    """Run metrics validation"""
    parser = argparse.ArgumentParser(
        description='Validate Prometheus metrics scraping'
    )
    parser.add_argument(
        '--endpoint',
        default='http://localhost:8000/metrics',
        help='Metrics endpoint URL (default: http://localhost:8000/metrics)'
    )
    parser.add_argument(
        '--timeout',
        type=int,
        default=5,
        help='Connection timeout in seconds (default: 5)'
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose logging'
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    logger.info("=" * 60)
    logger.info("Phase 3.10: Prometheus Scrape Validation")
    logger.info("=" * 60)
    
    # Validate metrics
    validator = MetricsValidator(args.endpoint, args.timeout)
    
    all_passed = True
    
    # Step 1: Fetch metrics
    if not validator.fetch_metrics():
        logger.error("❌ Failed to fetch metrics - cannot proceed")
        return 1
    
    # Step 2: Validate format
    if not validator.validate_format():
        all_passed = False
    
    # Step 3: Check expected metrics
    if not validator.validate_expected_metrics():
        all_passed = False
    
    # Step 4: Validate values
    if not validator.validate_metrics_have_values():
        all_passed = False
    
    # Report
    logger.info("=" * 60)
    if all_passed:
        logger.info("✅ All validations passed!")
        logger.info("✅ Prometheus can successfully scrape metrics")
        logger.info("✅ Ready for Grafana dashboard population")
    else:
        logger.warning("⚠️  Some validations failed - see above for details")
    
    report = validator.generate_report()
    if args.verbose:
        logger.debug(f"Report: {report}")
    
    return 0 if all_passed else 1


if __name__ == '__main__':
    sys.exit(main())
