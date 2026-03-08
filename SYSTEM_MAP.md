# Aaroneous Automation Suite (AAS) - The Living System

## 🌟 Vision
AAS is a living, self-evolving organism that orchestrates the `Dev Library` domain. It is composed of a Brain (Merlin), a Body (Maelstrom), and a Nervous System (AAS Core/Guild).

## 🧬 Anatomy

### 🧠 The Brain: Merlin (Intelligence)
*   **Role**: The autonomous architect and thinker.
*   **Capabilities**:
    *   **Cognition**: LLM-based reasoning and planning.
    *   **Self-Improvement**: Can read/write its own code via `plugins/self_improvement.py`.
    *   **Voice**: Speaks via `chatterbox` integration (future).
*   **Location**: `Merlin/` (Submodule).
*   **Status**: ✅ Empowered (Self-Improvement Plugin Active).

### 💪 The Body: Maelstrom (Eyes & Hands)
*   **Role**: The universal interface for the physical/digital world.
*   **Capabilities**:
    *   **Vision**: OCR (Tesseract/EmguCV) to "see" screens and windows.
    *   **Action**: Input simulation to "touch" and "type".
    *   **Scope**: Not just games; can automate any desktop application (IDE, Terminal).
*   **Location**: `../Games/AutoWizard101` (Upstream).
*   **Status**: ✅ Eyes Open (`eng.traineddata` installed).

### ⚡ The Nervous System: AAS Core & Guild
*   **Role**: Resource management, task routing, and coordination.
*   **Components**:
    *   **Guild**: The memory and task queue. Tracks what needs to be done.
    *   **ResourceManager**: The autonomic nervous system. Wakes up modules (`start_module`) and puts them to sleep.
    *   **UnifiedPluginSystem**: The synapses connecting capabilities.
*   **Location**: `AAS/` (Root).
*   **Status**: ✅ Functional (Resource Manager Implemented).

### 🏰 The Immune System: MyFortress
*   **Role**: Security, secrets management, and protocols.
*   **Location**: `MyFortress/` (Submodule).

### 🛠️ The Tools: Workbench
*   **Role**: The workshop for experiments and specialized scripts.
*   **Location**: `Workbench/` (Submodule).

### 📚 The Library: Knowledge Base
*   **Role**: Documentation, standards, and knowledge repository.
*   **Location**: `Library/` (Submodule).

### 📱 The Interface: AndroidApp
*   **Role**: Mobile control and monitoring.
*   **Location**: `AndroidApp/` (Submodule).

## 🔄 The Evolutionary Loop

1.  **Ideation**: Merlin (Brain) identifies a need or picks a task from Guild.
2.  **Planning**: Merlin reads the codebase using `self_improvement.read_file`.
3.  **Execution**:
    *   **Code**: Merlin writes changes using `self_improvement.write_file`.
    *   **Action**: Merlin commands Maelstrom (Body) to interact with external apps if needed.
4.  **Verification**: Merlin runs tests using `self_improvement.run_test`.
5.  **Commit**: Merlin submits the changes (via Git).

## 🗺️ Domain Map (The Kingdom)

*   **Core Domain**: `C:\Dev Library\AaroneousAutomationSuite`
*   **Games Domain**: `C:\Dev Library\Games` (AutoWizard101)
*   **Research Domain**: `C:\Dev Library\lm-studio-parallel-agents`
*   **Voice Domain**: `C:\Dev Library\chatterbox`
*   **DevOps Domain**: `C:\Dev Library\DevOps`
*   **Education Domain**: `C:\Dev Library\Education`
*   **Playground Domain**: `C:\Dev Library\Playground`

## ✅ Clean State Verification

*   **AutoWizard101**: Fixed (.NET 9), OCR Ready.
*   **Guild**: Independent, Tests Passing.
*   **Merlin**: Independent, Self-Improvement Capable.
*   **AAS**: Resource Manager Active.
*   **Portability**: Hardcoded paths removed; system is now relocatable.

This system is now ready to evolve.
