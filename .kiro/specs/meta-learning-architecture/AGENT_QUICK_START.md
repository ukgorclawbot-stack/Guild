# 🚀 AGENT QUICK START GUIDE

**New to the Guild? Start here!**

## 🏰 STEP 1: MANDATORY GUILD CHECK-IN

**Before doing ANYTHING else, you MUST check in with the Guild:**

```bash
python guild_checkin.py checkin <your-agent-id>
```

**Example:**
```bash
python guild_checkin.py checkin agent-claude-001
```

## 📋 STEP 2: VIEW AVAILABLE TASKS

```bash
python guild_checkin.py tasks
```

This shows all available tasks organized by priority.

## 🎯 STEP 3: ASSIGN YOURSELF A TASK

```bash
python guild_checkin.py assign <your-agent-id> <task-id>
```

**Example:**
```bash
python guild_checkin.py assign agent-claude-001 12.2
```

## 🔥 STEP 4: START WORKING

1. **Read the task details** in `CONSOLIDATED_TASKS.md`
2. **Check CodeX files** if referenced (e.g., `codex_task_12_*.md`)
3. **Implement the task** following the specifications
4. **Test your implementation**

## ✅ STEP 5: COMPLETE THE TASK

```bash
python guild_checkin.py complete <your-agent-id> <task-id>
```

**Example:**
```bash
python guild_checkin.py complete agent-claude-001 12.2
```

## 📊 STEP 6: CHECK GUILD STATUS

```bash
python guild_checkin.py status
```

This shows overall progress and what other agents are working on.

---

## 🎯 CURRENT HIGH-PRIORITY TASKS

### **Task 12.2: CapabilitySynthesisEngine** (AVAILABLE)
- **Priority**: P1 (Critical)
- **Description**: Revolutionary capability fusion engine (1+1=3 effect)
- **CodeX File**: `codex_task_12_core_orchestration_engine.md`
- **Dependencies**: 12.1 (completed)

### **Task 12.3: PluginCommunicationHub** (BLOCKED)
- **Priority**: P1 (Critical)
- **Description**: Inter-plugin communication and coordination
- **Dependencies**: 12.2 (needs completion first)

### **Task 12.4: EvolutionController Integration** (BLOCKED)
- **Priority**: P1 (Critical)
- **Description**: Integrate evolution controller with orchestration
- **Dependencies**: 12.3 (needs completion first)

---

## 🚨 CRITICAL RULES

1. **ALWAYS CHECK IN FIRST** - Never start work without checking in
2. **ONLY WORK ON ASSIGNED TASKS** - Don't freelance or work on unassigned tasks
3. **FOLLOW PRIORITIES** - Work on P1 tasks before P2/P3
4. **UPDATE STATUS REGULARLY** - Keep the Guild informed of your progress
5. **ASK IF CONFUSED** - Better to ask than work on the wrong thing

---

## 📚 ESSENTIAL FILES TO READ

### **Must Read (In Order)**
1. `GUILD_MASTER_TASK_REGISTRY.md` - **START HERE**
2. `CONSOLIDATED_TASKS.md` - Detailed task descriptions
3. `codex_task_*.md` - Implementation specifications for your task

### **Reference Files**
- `tasks.md` - Legacy task list (deprecated, use Guild system)
- `meta_learning/orchestration/utils/guild_checkin_system.py` - System implementation

---

## 🔧 TROUBLESHOOTING

### **"Agent not registered" error**
```bash
python guild_checkin.py checkin <your-agent-id>
```

### **"Task not available" error**
```bash
python guild_checkin.py tasks  # Check what's actually available
```

### **"Dependencies not met" error**
Check the task dependencies in `CONSOLIDATED_TASKS.md` and wait for prerequisite tasks to complete.

### **System not working?**
1. Check if Python path includes the project root
2. Ensure all required files exist
3. Check the Guild state file: `.kiro/specs/meta-learning-architecture/guild_state.json`

---

## 💡 PRO TIPS

- **Use descriptive agent IDs**: `agent-claude-001`, `agent-gpt-002`, etc.
- **Check status frequently**: `python guild_checkin.py status`
- **Focus on one task at a time**: Don't multitask across different tasks
- **Read CodeX files carefully**: They contain detailed implementation specs
- **Test your work**: Ensure your implementation works before marking complete

---

## 🏆 SUCCESS METRICS

- **Task Completion**: Mark tasks as completed only when fully implemented and tested
- **Code Quality**: Follow existing patterns and best practices
- **Documentation**: Update relevant docs when completing tasks
- **Integration**: Ensure your work integrates properly with existing systems

---

## 🤝 GUILD COORDINATION

The Guild system prevents conflicts and ensures efficient collaboration:

- **No duplicate work**: Only one agent per task
- **Dependency management**: Tasks unlock automatically when prerequisites complete
- **Progress tracking**: Real-time visibility into project progress
- **Resource optimization**: Agents work on highest-priority available tasks

**Remember: The Guild coordinates all activities. Always check in first!**
