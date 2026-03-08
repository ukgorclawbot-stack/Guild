# Lane A: Contract + Governance Expansion Design

**Date**: March 7, 2026  
**Status**: Planning phase (no execution started)  
**Target Completion**: 30-day planning deliverables (schema + examples + validators + governance)  
**Scope**: Experiment-to-Contract Promotion Pipeline (#2), Capability Lifecycle Optimizer (#3), Drift Signal Federation (#4)

---

## Executive Summary

Lane A standardizes evidence/promotions/lifecycle/drift semantics before deeper automation. This document provides:

1. **Contract Schema Design** — 7 new contract types with detailed JSON Schema specifications
2. **Example Payloads** — Representative instances for each contract type
3. **Governance & Approval Model** — Decision gates, owners, fail-closed semantics
4. **Cross-Repo Dependency Matrix** — Producers, consumers, and coordination points
5. **Readiness Rubric** — Validation checklist before implementation

**Key Principle**: All contracts follow existing AAS patterns (JSON Schema 2020-12, pattern-based IDs, `schema_version` constant, `*_at_utc` timestamps).

---

## Part 1: Contract Schema Specifications

### Domain 1: Experiment-to-Contract Promotion Pipeline

**Overview**: Formal path from experiment evidence to contract version proposals, anchored in Merlin outputs and Library validation.

#### 1.1) `experiment.evidence.packet.v1`

**Purpose**: Encapsulates evidence from a Merlin experiment run—source data for promotion decisions.

**Producer**: Merlin (discovery/experiment workers)  
**Consumer**: Library (promotion validator), AAS (promotion dashboard)  
**Authority**: Library (contract definition + validation rules)

**JSON Schema**:
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://aas.local/library/contracts/governance/experiment_evidence_packet.v1.schema.json",
  "title": "Experiment Evidence Packet",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "packet_id",
    "experiment_id",
    "hypothesis",
    "evidence_type",
    "confidence_score",
    "sample_size",
    "produced_at_utc"
  ],
  "properties": {
    "schema_version": {
      "type": "integer",
      "const": 1
    },
    "packet_id": {
      "type": "string",
      "pattern": "^pkt-[a-f0-9]{12,40}$",
      "description": "Unique packet identifier"
    },
    "experiment_id": {
      "type": "string",
      "pattern": "^exp-[a-f0-9]{12,40}$",
      "description": "Reference to parent experiment in Merlin"
    },
    "hypothesis": {
      "type": "string",
      "minLength": 10,
      "description": "Clear statement of the testable claim"
    },
    "evidence_type": {
      "type": "string",
      "enum": [
        "quantitative",
        "qualitative",
        "mixed",
        "comparative",
        "longitudinal"
      ]
    },
    "confidence_score": {
      "type": "number",
      "minimum": 0,
      "maximum": 1.0,
      "description": "Bayesian posterior confidence (0.0-1.0)"
    },
    "sample_size": {
      "type": "integer",
      "minimum": 1,
      "description": "Number of observations/trials"
    },
    "effect_size": {
      "type": "number",
      "description": "Cohen's d or similar effect measure"
    },
    "p_value": {
      "type": "number",
      "minimum": 0,
      "maximum": 1.0,
      "description": "Statistical significance level"
    },
    "artifacts": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "type": {
            "type": "string",
            "enum": ["plot", "table", "log", "report", "raw_data"]
          },
          "url": {
            "type": "string",
            "format": "uri"
          },
          "description": {
            "type": "string"
          }
        }
      }
    },
    "limitations": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "description": "Known confounds, biases, threats to validity"
    },
    "produced_at_utc": {
      "type": "string",
      "format": "date-time"
    }
  }
}
```

**Example Payload**:
```json
{
  "schema_version": 1,
  "packet_id": "pkt-exp20260307a1b2c3d4e5f6",
  "experiment_id": "exp-drift-signal-detector-20260306",
  "hypothesis": "Hierarchical Partition Keys reduce cross-partition query latency by >30% for multi-tenant workloads",
  "evidence_type": "quantitative",
  "confidence_score": 0.87,
  "sample_size": 250,
  "effect_size": 0.65,
  "p_value": 0.003,
  "artifacts": [
    {
      "type": "plot",
      "url": "s3://aas-artifacts/exp-drift-signal-detector/latency_comparison.png",
      "description": "Mean latency by query type (HPK vs single-level PK)"
    },
    {
      "type": "report",
      "url": "s3://aas-artifacts/exp-drift-signal-detector/statistical_summary.pdf",
      "description": "Full statistical analysis and confidence intervals"
    }
  ],
  "limitations": [
    "Test workload is synthetic; real customer patterns may differ",
    "Sample includes only read-heavy scenarios; write performance not tested",
    "Regional variation not controlled"
  ],
  "produced_at_utc": "2026-03-07T09:45:00Z"
}
```

---

#### 1.2) `contract.promotion.proposal.v1`

**Purpose**: Formal request to promote evidence into a contract version (or update existing schema).

**Producer**: Library CLI or Merlin integration (humans + recommendation engine)  
**Consumer**: Library (approval gates), AAS (proposal dashboard)  
**Authority**: Library

**JSON Schema**:
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://aas.local/library/contracts/governance/contract_promotion_proposal.v1.schema.json",
  "title": "Contract Promotion Proposal",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "proposal_id",
    "contract_name",
    "promotion_type",
    "evidence_packets",
    "proposed_by",
    "created_at_utc"
  ],
  "properties": {
    "schema_version": {
      "type": "integer",
      "const": 1
    },
    "proposal_id": {
      "type": "string",
      "pattern": "^prop-[a-f0-9]{12,40}$"
    },
    "contract_name": {
      "type": "string",
      "description": "Target contract name (e.g., 'ops.drift.signal.v2')"
    },
    "promotion_type": {
      "type": "string",
      "enum": [
        "new_contract",
        "schema_update",
        "schema_deprecation",
        "validator_enhancement"
      ]
    },
    "evidence_packets": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "string",
        "pattern": "^pkt-[a-f0-9]{12,40}$"
      },
      "description": "References to supporting experiment evidence"
    },
    "proposed_change": {
      "type": "object",
      "properties": {
        "schema_additions": {
          "type": "array",
          "items": {
            "type": "object"
          },
          "description": "New fields or property definitions"
        },
        "schema_removals": {
          "type": "array",
          "items": {
            "type": "string"
          },
          "description": "Fields to deprecate"
        },
        "compatibility_notes": {
          "type": "string",
          "description": "Migration path for existing data"
        }
      }
    },
    "proposed_by": {
      "type": "string",
      "description": "User ID or service name (e.g., 'automation@aas', 'alice@example.com')"
    },
    "approval_owner": {
      "type": "string",
      "description": "Federation lead or domain expert responsible for decision"
    },
    "created_at_utc": {
      "type": "string",
      "format": "date-time"
    }
  }
}
```

**Example Payload**:
```json
{
  "schema_version": 1,
  "proposal_id": "prop-20260307a1b2c3d4e5f6",
  "contract_name": "ops.drift.signal.v2",
  "promotion_type": "schema_update",
  "evidence_packets": [
    "pkt-exp20260307a1b2c3d4e5f6",
    "pkt-exp20260306x7y8z9w0v1"
  ],
  "proposed_change": {
    "schema_additions": [
      {
        "field_name": "severity_classification",
        "type": "enum",
        "values": ["critical", "high", "medium", "low"],
        "rationale": "Evidence shows 3-tier severity model sufficient for routing decisions"
      },
      {
        "field_name": "remediation_hint",
        "type": "string",
        "rationale": "Operators need guidance on corrective actions"
      }
    ],
    "schema_removals": [
      "risk_percentile"
    ],
    "compatibility_notes": "v1 consumers can map risk_percentile → severity_classification using lookup table; new v2 consumers emit both during 6-month transition window"
  },
  "proposed_by": "automation@aas",
  "approval_owner": "federation_lead@aas",
  "created_at_utc": "2026-03-07T10:00:00Z"
}
```

---

#### 1.3) `contract.promotion.verdict.v1`

**Purpose**: Decision outcome (approve/defer/reject) on a promotion proposal, with justification.

**Producer**: Library approval gate (human or policy-gated automation)  
**Consumer**: AAS (workflow execution), Library (audit trail)  
**Authority**: Library

**JSON Schema**:
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://aas.local/library/contracts/governance/contract_promotion_verdict.v1.schema.json",
  "title": "Contract Promotion Verdict",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "verdict_id",
    "proposal_id",
    "decision",
    "decided_by",
    "decided_at_utc"
  ],
  "properties": {
    "schema_version": {
      "type": "integer",
      "const": 1
    },
    "verdict_id": {
      "type": "string",
      "pattern": "^verd-[a-f0-9]{12,40}$"
    },
    "proposal_id": {
      "type": "string",
      "pattern": "^prop-[a-f0-9]{12,40}$"
    },
    "decision": {
      "type": "string",
      "enum": [
        "approved",
        "approved_with_conditions",
        "deferred",
        "rejected"
      ]
    },
    "conditions": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "description": "Required actions before implementation (if approved_with_conditions)"
    },
    "justification": {
      "type": "string",
      "minLength": 10,
      "description": "Explanation of decision rationale"
    },
    "risk_assessment": {
      "type": "object",
      "properties": {
        "breaking_change_risk": {
          "type": "string",
          "enum": ["none", "low", "medium", "high"]
        },
        "adoption_friction": {
          "type": "string",
          "enum": ["none", "low", "medium", "high"]
        },
        "validation_confidence": {
          "type": "number",
          "minimum": 0,
          "maximum": 1.0
        }
      }
    },
    "decided_by": {
      "type": "string"
    },
    "decided_at_utc": {
      "type": "string",
      "format": "date-time"
    },
    "effective_date": {
      "type": "string",
      "format": "date",
      "description": "When change takes effect in production (if approved)"
    }
  }
}
```

**Example Payload**:
```json
{
  "schema_version": 1,
  "verdict_id": "verd-20260307a1b2c3d4e5f6",
  "proposal_id": "prop-20260307a1b2c3d4e5f6",
  "decision": "approved_with_conditions",
  "conditions": [
    "Provide migration guide for v1 → v2 in Library docs/governance/",
    "Merge compatibility shim in AAS before v2 rollout",
    "Stage rollout to 5 pilot repos first, verify for 1 week"
  ],
  "justification": "Evidence strongly supports severity classification (p<0.01). Remediation hint valuable for ops. Risk is low with staged rollout and compatibility layer.",
  "risk_assessment": {
    "breaking_change_risk": "low",
    "adoption_friction": "medium",
    "validation_confidence": 0.89
  },
  "decided_by": "federation_lead@aas",
  "decided_at_utc": "2026-03-08T14:30:00Z",
  "effective_date": "2026-04-07"
}
```

---

### Domain 2: Capability Lifecycle Optimizer

**Overview**: Systematic state/version transitions for capabilities from idea → prototype → stable → deprecated.

#### 2.1) `capability.lifecycle.state.v1`

**Purpose**: Snapshot of a capability's current lifecycle state, governance status, and debt signals.

**Producer**: Library registry updater, AAS lifecycle orchestrator  
**Consumer**: Dashboards, rebalance automation, deprecation enforcement  
**Authority**: Library

**JSON Schema**:
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://aas.local/library/contracts/governance/capability_lifecycle_state.v1.schema.json",
  "title": "Capability Lifecycle State",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "capability_id",
    "current_state",
    "state_entered_at_utc"
  ],
  "properties": {
    "schema_version": {
      "type": "integer",
      "const": 1
    },
    "capability_id": {
      "type": "string",
      "pattern": "^cap-[a-z0-9-]+$",
      "description": "Unique capability identifier (e.g., cap-hierarchical-partition-keys)"
    },
    "current_state": {
      "type": "string",
      "enum": [
        "idea",
        "prototype",
        "beta",
        "stable",
        "mature",
        "sunset",
        "deprecated"
      ]
    },
    "state_entered_at_utc": {
      "type": "string",
      "format": "date-time",
      "description": "When capability entered current state"
    },
    "version": {
      "type": "string",
      "pattern": "^v[0-9]+\\.[0-9]+\\.[0-9]+(-[a-z0-9]+)?$",
      "description": "Semantic version of capability"
    },
    "repositories": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "description": "List of repos where capability is integrated"
    },
    "dependencies": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "depends_on_capability": {
            "type": "string"
          },
          "constraint": {
            "type": "string",
            "enum": ["required_before_transition", "required_for_deprecation"]
          }
        }
      }
    },
    "debt_signals": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "signal_type": {
            "type": "string",
            "enum": ["technical_debt", "adoption_lag", "unmaintained", "deprecation_pending"]
          },
          "severity": {
            "type": "string",
            "enum": ["low", "medium", "high"]
          },
          "details": {
            "type": "string"
          }
        }
      },
      "description": "Known quality or maintenance issues"
    },
    "adoption_metrics": {
      "type": "object",
      "properties": {
        "active_users": {
          "type": "integer"
        },
        "weekly_usage_count": {
          "type": "integer"
        },
        "satisfaction_score": {
          "type": "number",
          "minimum": 0,
          "maximum": 5
        }
      }
    },
    "sunset_plan": {
      "type": "object",
      "properties": {
        "target_deprecation_date": {
          "type": "string",
          "format": "date"
        },
        "replacement_capability": {
          "type": "string"
        },
        "migration_path": {
          "type": "string"
        }
      },
      "description": "For sunset/deprecated states only"
    }
  }
}
```

**Example Payload**:
```json
{
  "schema_version": 1,
  "capability_id": "cap-hierarchical-partition-keys",
  "current_state": "beta",
  "state_entered_at_utc": "2026-02-15T08:00:00Z",
  "version": "1.0.0-beta.2",
  "repositories": [
    "Library",
    "Merlin",
    "AAS"
  ],
  "dependencies": [
    {
      "depends_on_capability": "cap-partition-key-analytics",
      "constraint": "required_before_transition"
    }
  ],
  "debt_signals": [
    {
      "signal_type": "adoption_lag",
      "severity": "medium",
      "details": "3 of 8 repos have not integrated HPK despite documentation; may indicate discovery gap"
    },
    {
      "signal_type": "technical_debt",
      "severity": "low",
      "details": "Migration tooling for existing single-level keys needs enhancement"
    }
  ],
  "adoption_metrics": {
    "active_users": 12,
    "weekly_usage_count": 47,
    "satisfaction_score": 4.2
  }
}
```

---

#### 2.2) `capability.lifecycle.transition.v1`

**Purpose**: Request and approval for capability to move to next state (e.g., beta → stable).

**Producer**: AAS orchestrator, humans  
**Consumer**: Library (gates), AAS (workflow)  
**Authority**: Library

**JSON Schema**:
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://aas.local/library/contracts/governance/capability_lifecycle_transition.v1.schema.json",
  "title": "Capability Lifecycle Transition",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "transition_id",
    "capability_id",
    "from_state",
    "to_state",
    "requested_at_utc"
  ],
  "properties": {
    "schema_version": {
      "type": "integer",
      "const": 1
    },
    "transition_id": {
      "type": "string",
      "pattern": "^trans-[a-f0-9]{12,40}$"
    },
    "capability_id": {
      "type": "string",
      "pattern": "^cap-[a-z0-9-]+$"
    },
    "from_state": {
      "type": "string",
      "enum": [
        "idea",
        "prototype",
        "beta",
        "stable",
        "mature",
        "sunset",
        "deprecated"
      ]
    },
    "to_state": {
      "type": "string",
      "enum": [
        "idea",
        "prototype",
        "beta",
        "stable",
        "mature",
        "sunset",
        "deprecated"
      ]
    },
    "justification": {
      "type": "string",
      "minLength": 20,
      "description": "Why transition is ready now"
    },
    "readiness_evidence": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "criterion": {
            "type": "string",
            "enum": [
              "test_coverage",
              "documentation_complete",
              "performance_validated",
              "security_reviewed",
              "adoption_threshold",
              "incident_free_window"
            ]
          },
          "met": {
            "type": "boolean"
          },
          "evidence_url": {
            "type": "string"
          }
        }
      }
    },
    "requested_by": {
      "type": "string"
    },
    "requested_at_utc": {
      "type": "string",
      "format": "date-time"
    },
    "approval_status": {
      "type": "string",
      "enum": ["pending", "approved", "rejected"],
      "default": "pending"
    },
    "approval_owner": {
      "type": "string",
      "description": "Who has authority to approve"
    }
  }
}
```

---

#### 2.3) `capability.lifecycle.debt.v1`

**Purpose**: Tracking and remediation planning for technical debt tied to capability states.

**Producer**: Incident reviews (Guild), maintenance checks  
**Consumer**: Portfolio rebalancer, dashboards  
**Authority**: Library

**JSON Schema**:
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://aas.local/library/contracts/governance/capability_lifecycle_debt.v1.schema.json",
  "title": "Capability Lifecycle Debt",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "debt_id",
    "capability_id",
    "debt_type",
    "identified_at_utc"
  ],
  "properties": {
    "schema_version": {
      "type": "integer",
      "const": 1
    },
    "debt_id": {
      "type": "string",
      "pattern": "^debt-[a-f0-9]{12,40}$"
    },
    "capability_id": {
      "type": "string",
      "pattern": "^cap-[a-z0-9-]+$"
    },
    "debt_type": {
      "type": "string",
      "enum": [
        "documentation",
        "testing",
        "performance",
        "security",
        "refactoring",
        "migration_tooling",
        "deprecation_path"
      ]
    },
    "severity": {
      "type": "string",
      "enum": ["low", "medium", "high", "critical"]
    },
    "description": {
      "type": "string",
      "minLength": 10
    },
    "identified_at_utc": {
      "type": "string",
      "format": "date-time"
    },
    "identified_by": {
      "type": "string"
    },
    "remediation_plan": {
      "type": "object",
      "properties": {
        "plan_summary": {
          "type": "string"
        },
        "estimated_effort_hours": {
          "type": "number"
        },
        "target_completion_date": {
          "type": "string",
          "format": "date"
        },
        "owner": {
          "type": "string"
        }
      }
    },
    "blocks_state_transition": {
      "type": "string",
      "description": "If present, capability cannot transition past this state until debt resolved"
    },
    "status": {
      "type": "string",
      "enum": ["open", "in_progress", "resolved"],
      "default": "open"
    }
  }
}
```

---

### Domain 3: Drift Signal Federation

**Overview**: Unified drift signals (config/contract/runtime/policy) with shared severity model.

#### 3.1) `ops.drift.signal.v2`

**Purpose**: Typed drift observation with severity, remediation hints, and federation routing.

**Producer**: Merlin (drift checkers), AAS (runtime monitors)  
**Consumer**: Library (aggregation), AAS (dashboards), incident handlers  
**Authority**: Library

**JSON Schema**:
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://aas.local/library/contracts/governance/ops_drift_signal.v2.schema.json",
  "title": "Ops Drift Signal v2",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "signal_id",
    "drift_type",
    "severity",
    "detected_at_utc"
  ],
  "properties": {
    "schema_version": {
      "type": "integer",
      "const": 2
    },
    "signal_id": {
      "type": "string",
      "pattern": "^sig-[a-f0-9]{12,40}$"
    },
    "drift_type": {
      "type": "string",
      "enum": [
        "config_mismatch",
        "contract_violation",
        "runtime_anomaly",
        "policy_violation",
        "dependency_mismatch",
        "version_skew"
      ]
    },
    "severity": {
      "type": "string",
      "enum": ["critical", "high", "medium", "low"],
      "description": "3-tier severity for routing decisions"
    },
    "affected_resource": {
      "type": "object",
      "properties": {
        "resource_type": {
          "type": "string",
          "enum": ["repository", "capability", "service", "contract", "policy"]
        },
        "resource_id": {
          "type": "string"
        },
        "repository": {
          "type": "string",
          "description": "Which repo the drift affects"
        }
      }
    },
    "expected_state": {
      "type": "string",
      "description": "What should be true"
    },
    "observed_state": {
      "type": "string",
      "description": "What we found instead"
    },
    "remediation_hint": {
      "type": "string",
      "description": "Suggested corrective action (from producer)"
    },
    "runbook_reference": {
      "type": "string",
      "format": "uri",
      "description": "Link to documented remediation process"
    },
    "detected_at_utc": {
      "type": "string",
      "format": "date-time"
    },
    "detected_by": {
      "type": "string",
      "description": "Detector service/component name"
    },
    "first_occurrence": {
      "type": "string",
      "format": "date-time",
      "description": "When was drift first seen (may be before detection)"
    },
    "recurrence_count": {
      "type": "integer",
      "minimum": 0,
      "description": "How many times this signal has recurred"
    },
    "tags": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "federation_action_required": {
      "type": "boolean",
      "description": "True if requires cross-repo coordination"
    }
  }
}
```

**Example Payload**:
```json
{
  "schema_version": 2,
  "signal_id": "sig-20260307drift001",
  "drift_type": "config_mismatch",
  "severity": "high",
  "affected_resource": {
    "resource_type": "capability",
    "resource_id": "cap-hierarchical-partition-keys",
    "repository": "Merlin"
  },
  "expected_state": "Partition key schema validated against contract v1.5",
  "observed_state": "Merlin schema still references contract v1.3; v1.5 changes not applied",
  "remediation_hint": "Run migration script in Merlin/scripts/migrate_contract_refs.py --from=v1.3 --to=v1.5",
  "runbook_reference": "https://aas.local/library/runbooks/contract_mismatch_remediation.md",
  "detected_at_utc": "2026-03-07T11:00:00Z",
  "detected_by": "aas.contract_validator",
  "first_occurrence": "2026-03-06T22:30:00Z",
  "recurrence_count": 2,
  "tags": ["contract", "migration", "config"],
  "federation_action_required": false
}
```

---

#### 3.2) `ops.drift.bundle.v1`

**Purpose**: Aggregated set of drift signals for dashboard, alert batching, and remediation batching.

**Producer**: Library aggregator  
**Consumer**: AAS dashboards, incident handlers, automation  
**Authority**: Library

**JSON Schema**:
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://aas.local/library/contracts/governance/ops_drift_bundle.v1.schema.json",
  "title": "Ops Drift Bundle",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "bundle_id",
    "signals",
    "created_at_utc"
  ],
  "properties": {
    "schema_version": {
      "type": "integer",
      "const": 1
    },
    "bundle_id": {
      "type": "string",
      "pattern": "^bundle-[a-f0-9]{12,40}$"
    },
    "signals": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "string",
        "pattern": "^sig-[a-f0-9]{12,40}$"
      },
      "description": "List of signal_ids in this bundle"
    },
    "critical_count": {
      "type": "integer",
      "minimum": 0
    },
    "high_count": {
      "type": "integer",
      "minimum": 0
    },
    "medium_count": {
      "type": "integer",
      "minimum": 0
    },
    "low_count": {
      "type": "integer",
      "minimum": 0
    },
    "affected_repositories": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "drift_categories": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "description": "Unique drift types in bundle"
    },
    "requires_federation_action": {
      "type": "boolean",
      "description": "True if any signal requires cross-repo coordination"
    },
    "created_at_utc": {
      "type": "string",
      "format": "date-time"
    },
    "created_by": {
      "type": "string",
      "description": "Aggregation service identifier"
    }
  }
}
```

---

## Part 2: Cross-Repo Dependency Matrix

| Contract Name | Producer(s) | Consumer(s) | Authority | Primary Repo | Dependencies |
|---|---|---|---|---|---|
| `experiment.evidence.packet.v1` | Merlin | Library, AAS | Library | Library | None |
| `contract.promotion.proposal.v1` | Library CLI, Merlin | Library, AAS | Library | Library | `experiment.evidence.packet.v1` |
| `contract.promotion.verdict.v1` | Library | AAS, audit trail | Library | Library | `contract.promotion.proposal.v1` |
| `capability.lifecycle.state.v1` | Library registry, AAS | Dashboards, rebalancer | Library | Library | None |
| `capability.lifecycle.transition.v1` | AAS, humans | Library gates, workflow | Library | Library | `capability.lifecycle.state.v1` |
| `capability.lifecycle.debt.v1` | Guild, maintenance | Portfolio rebalancer | Library | Library | `capability.lifecycle.state.v1` |
| `ops.drift.signal.v2` | Merlin, AAS | Library, dashboards | Library | Library | None |
| `ops.drift.bundle.v1` | Library aggregator | AAS dashboards, incident | Library | Library | `ops.drift.signal.v2` |

---

## Part 3: Governance & Approval Model

### Decision Gates (Fail-Closed)

#### Gate 1: Promotion Proposal Review
- **Trigger**: `contract.promotion.proposal.v1` created
- **Owner**: Federation Lead (Library)
- **Criteria**:
  - Evidence packets present and valid (p-value < 0.05 preferred)
  - Confidence score ≥ 0.75
  - Limited scope (non-breaking preferred; breaking requires strong justification)
  - Compatibility notes provided
- **Action**: Approve → verdict issued; Defer → conditions set; Reject → closure
- **Fail-Closed Default**: Defer (no promotion until criteria met)

#### Gate 2: Lifecycle State Transition Review
- **Trigger**: `capability.lifecycle.transition.v1` created
- **Owner**: Capability steward (varies by repo)
- **Criteria** (example: beta → stable):
  - Test coverage ≥ 90%
  - Documentation complete (README, API docs, migration guide)
  - Performance validated against SLOs
  - Zero critical security issues
  - Adoption in ≥ 3 repos for 2+ weeks
  - Incident-free for 14 days
- **Action**: Approve → state changes; Reject → stays in current state
- **Fail-Closed Default**: Reject (requires explicit approval)

#### Gate 3: Drift Signal Escalation
- **Trigger**: `ops.drift.signal.v2` with severity=critical or federation_action_required=true
- **Owner**: On-call incident lead
- **Criteria**:
  - Signal verified (not spurious)
  - Remediation hint provided or runbook exists
  - Impact assessment completed
- **Action**: Escalate → incident ticket created; Acknowledge → monitoring; Dismiss → with justification
- **Fail-Closed Default**: Escalate (conservative on critical signals)

---

### Approval Owners & Routing

| Gate | Primary Owner | Backup | Escalation Path |
|---|---|---|---|
| Promotion Proposal | Federation Lead (Library) | CTO | CTO + team review |
| Lifecycle Transition | Repo Steward | Federation Lead | Federation + security council |
| Drift Escalation | On-Call Incident Lead | Ops Manager | Ops + CTO |

---

### Fail-Closed Semantics

1. **Promotion**: No change to contract unless explicitly approved
2. **Lifecycle**: No state transition unless criteria met + approved
3. **Drift**: Critical signals always escalate unless explicitly dismissed with justification

---

## Part 4: Implementation Readiness Checklist

### Contract Readiness
- [ ] Schema defined (JSON Schema 2020-12)
- [ ] Example payloads created and validated
- [ ] Validator logic specified (where applicable)
- [ ] Backward compatibility plan documented
- [ ] Registry entry template prepared

### Governance Readiness
- [ ] Decision owner identified (per gate)
- [ ] Approval criteria documented
- [ ] Fail-closed default specified
- [ ] Escalation path defined
- [ ] SLA for decision turnaround set

### Operational Readiness
- [ ] Runbook template prepared (remediation for drift, migration for promotion, etc.)
- [ ] Rollback procedure specified
- [ ] Monitoring/alerting hooks identified
- [ ] On-call rotation updated with new gates

### Evidence Readiness
- [ ] Success criteria defined (metrics, thresholds)
- [ ] Failure criteria defined (when to roll back)
- [ ] Measurement approach specified (what data to collect)
- [ ] Baseline/benchmark identified

### Compatibility Readiness
- [ ] Migration path for existing v1 data documented
- [ ] Shim/adapter strategy for gradual rollout identified
- [ ] Timeline for full v1 → v2 transition specified
- [ ] Consumer impact assessment completed

---

## Part 5: First-Read Sequence for Implementation

When ready to move from planning to implementation, follow this order:

1. **Create `experiment.evidence.packet.v1` schema** + validator
   - Enables Merlin to produce evidence; unlocks upstream promotions
2. **Create `contract.promotion.proposal.v1` + `contract.promotion.verdict.v1` schemas**
   - Adds Library promotion gates
3. **Wire Library approval gate + AAS dashboard** for promotions
4. **Create `ops.drift.signal.v2` schema** + validator
5. **Create `ops.drift.bundle.v1`** + aggregation logic
6. **Create drift dashboard + alerting** in AAS
7. **Create `capability.lifecycle.*` schemas** (state, transition, debt)
8. **Wire lifecycle gates** in Library
9. **Create lifecycle dashboard** + rebalance recommendations
10. **Pilot with one capability** (e.g., HPK) end-to-end

---

## Part 6: Lane A Success Criteria (30-Day Target)

- **Deliverable**: All 7 schemas + examples + validators + governance docs ✓ (planning phase complete)
- **Quality Gate**: Zero schema validation errors; all examples pass validator
- **Documentation**: Runbooks, migration guides, approval criteria published
- **Readiness**: Implementation team can begin phased rollout without further planning
- **Risk**: <5% breaking changes to existing consumers during transition period

---

## Next Steps

1. **User Review** — Validate schema design, governance model, and dependencies
2. **Refinement** — Adjust severity tiers, approval criteria, readiness rubric based on feedback
3. **Handoff to Implementation** — Package planning docs + schema specs for execution phase
4. **Optional: Per-Domain Runbooks** — Create detailed runbooks for each gate (promotion, lifecycle, drift escalation)

