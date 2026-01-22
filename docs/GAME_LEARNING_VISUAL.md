# Game Learning: Visual Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     GAME LEARNING PIPELINE OVERVIEW                         │
└─────────────────────────────────────────────────────────────────────────────┘

Phase 1-2: DATA COLLECTION & ENCODING (Months 1-4)
═══════════════════════════════════════════════════

   ┌──────────────┐        ┌──────────────┐        ┌──────────────┐
   │   Player     │        │  Maelstrom   │        │  AAS Hub     │
   │   (Human)    │───────▶│  (C# Client) │───────▶│  Recorder    │
   │   Gameplay   │ Actions│  OCR+Vision  │ gRPC   │  Plugin      │
   └──────────────┘        └──────────────┘        └──────────────┘
                                  │                        │
                                  │ Screenshots            │ State+Action
                                  ▼                        ▼
                            ┌──────────────┐        ┌──────────────┐
                            │   Vision     │        │   Episode    │
                            │   Encoder    │        │   Dataset    │
                            │  (ViT/ResNet)│        │   (JSON)     │
                            └──────────────┘        └──────────────┘
                                  │                        │
                                  └────────┬───────────────┘
                                           ▼
                                  ┌──────────────────┐
                                  │  Unified State   │
                                  │  [Vision(512) +  │
                                  │   Stats(50) +    │
                                  │   Temporal(128)] │
                                  └──────────────────┘


Phase 3: BEHAVIORAL CLONING (Months 4-7)
═══════════════════════════════════════

   ┌──────────────────────────────────────────────────────────┐
   │              TRAINING LOOP                               │
   │                                                           │
   │   ┌──────────┐    ┌──────────┐    ┌──────────┐         │
   │   │ Episode  │───▶│  Policy  │───▶│  Train   │         │
   │   │ Dataset  │    │  Network │    │  (SGD)   │         │
   │   └──────────┘    └──────────┘    └──────────┘         │
   │                         │               │                │
   │                         │ Checkpoints   │ Loss          │
   │                         ▼               ▼                │
   │                   ┌──────────┐    ┌──────────┐         │
   │                   │  Model   │    │TensorBoard│         │
   │                   │ Storage  │    │   Logs    │         │
   │                   └──────────┘    └──────────┘         │
   └──────────────────────────────────────────────────────────┘
                                │
                                │ Trained Model
                                ▼
                       ┌──────────────────┐
                       │  Inference Engine │
                       │  (Real-time)      │
                       └──────────────────┘
                                │
                                │ Action Prediction
                                ▼
                       ┌──────────────────┐
                       │   Maelstrom      │
                       │   Command API    │
                       └──────────────────┘
                                │
                                │ Execute
                                ▼
                       ┌──────────────────┐
                       │   Wizard101      │
                       │   (Game)         │
                       └──────────────────┘


Phase 4: GHOST MODE (Months 7-9)
═══════════════════════════════

   Human Player ─┐
                 ├──▶ Decision Point ◄─── AI Policy
                 │         │
   Override ─────┘         │
                           ▼
                    ┌─────────────┐
                    │   Action    │
                    │   Executed  │
                    └─────────────┘
                           │
                           ▼
                    ┌─────────────┐
                    │ Corrections │
                    │   Logged    │
                    └─────────────┘
                           │
                           ▼
                    ┌─────────────┐
                    │  DAgger     │
                    │  Retraining │
                    └─────────────┘


Phase 5-6: MULTI-TASK & RL (Months 9-18)
════════════════════════════════════════

   ┌──────────────────────────────────────────────────────┐
   │        TASK-CONDITIONED POLICY                       │
   │                                                       │
   │   [State] + [Task Embedding]  ──▶  [Action Probs]  │
   │      │            │                        │         │
   │      │            │                        │         │
   │   Vision      "Complete           Move Forward      │
   │   Features    Unicorn Way"        Cast Spell        │
   │                                    ...               │
   └──────────────────────────────────────────────────────┘
                           │
                           │ RL Optimization (PPO/SAC)
                           ▼
   ┌──────────────────────────────────────────────────────┐
   │      SELF-PLAY ENVIRONMENT                           │
   │                                                       │
   │   Agent ─────▶ Environment ─────▶ Reward            │
   │     ▲              │                │                │
   │     │              │                │                │
   │     └──────────────┴────────────────┘                │
   │         (Experience Replay Buffer)                   │
   └──────────────────────────────────────────────────────┘


DATA FLOW SUMMARY
═════════════════

Raw Gameplay ──▶ Screenshots + Actions ──▶ Training Dataset ──▶ Trained Model ──▶ Autonomous Agent


TECH STACK
══════════

├─ Data Collection
│  ├─ Python (CaptureManager)
│  ├─ gRPC (State streaming)
│  └─ OpenCV (Screenshot capture)
│
├─ ML Training
│  ├─ PyTorch (Models)
│  ├─ Stable-Baselines3 (RL)
│  ├─ HuggingFace (Vision encoders)
│  └─ TensorBoard (Monitoring)
│
└─ Deployment
   ├─ AAS Hub (Orchestration)
   ├─ Maelstrom (Game control)
   └─ Redis (State caching)


FILE STRUCTURE
══════════════

plugins/imitation_learning/
├── capture_manager.py      ← Phase 1: Data collection
├── vision_encoder.py        ← Phase 2: State encoding
├── models/
│   └── policy_network.py    ← Phase 3: BC model
├── training/
│   ├── bc_trainer.py        ← Phase 3: Training loop
│   └── rl_trainer.py        ← Phase 6: RL training
├── inference_engine.py      ← Phase 3: Real-time inference
└── ghost_mode.py            ← Phase 4: Human-in-the-loop

data/
├── episodes/                ← Recorded gameplay
├── models/                  ← Trained checkpoints
└── logs/                    ← TensorBoard logs


KEY METRICS
═══════════

Phase 1-2: Foundation
├─ Dataset Size: 20+ hours
├─ Vision Accuracy: 95%+
└─ Data Quality: <5% corruption

Phase 3-4: Behavioral Cloning
├─ Quest Success: 80% → 90%
├─ Action Accuracy: 85%+
└─ Latency: <100ms

Phase 5-6: Advanced
├─ Transfer Learning: 3+ new quests
├─ RL Efficiency: +20% vs human
└─ Safety: 0 critical errors


TIMELINE
════════

Month 1-2   ███▓▓▓▓▓▓▓▓▓  Phase 1: Data Collection
Month 2-4   ▓▓▓███▓▓▓▓▓▓  Phase 2: Vision Encoding
Month 4-7   ▓▓▓▓▓▓███▓▓▓  Phase 3: Behavioral Cloning ⭐
Month 7-9   ▓▓▓▓▓▓▓▓███▓  Phase 4: Ghost Mode
Month 9-12  ▓▓▓▓▓▓▓▓▓███  Phase 5: Multi-Task
Month 12-18 ▓▓▓▓▓▓▓▓▓▓██  Phase 6: Reinforcement Learning

Legend: █ Active  ▓ Waiting


QUICK START
═══════════

1. Install Dependencies
   $ pip install torch stable-baselines3 tensorboard

2. Setup Data Dirs
   $ python scripts/setup_ml_dirs.py

3. Record First Episode
   $ python scripts/collect_demonstrations.py

4. Train Policy (Phase 3)
   $ python scripts/train_policy.py --epochs 50

5. Deploy Model
   $ python core/main.py  # Auto-loads trained model


RELATED DOCS
════════════

📋 GAME_AUTOMATION_ROADMAP.md    - Full 6-phase plan
🛠️ GAME_LEARNING_INTEGRATION.md  - Developer guide
📊 GAME_LEARNING_STATUS.md        - Current progress
🏠 README.md                      - Project overview
```
