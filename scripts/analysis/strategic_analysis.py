import json
from collections import defaultdict, deque

data = json.load(open(
    r'c:\Dev library\AaroneousAutomationSuite\.kiro\specs\meta-learning-architecture\guild_state.json'))

def get_unlock_chain(start_task_id, all_tasks):
    """Calculate how many tasks would be unlocked by completing a task"""
    unlocked = set()
    queue = deque([start_task_id])
    processed = set()
    
    while queue:
        current_id = queue.popleft()
        if current_id in processed:
            continue
        processed.add(current_id)
        
        # Find tasks that depend on current_id
        for task in all_tasks:
            if current_id in task.get('dependencies', []):
                if task['status'] != 'completed':
                    unlocked.add(task['task_id'])
                    queue.append(task['task_id'])
    
    return unlocked

assigned_tasks = [t for t in data['tasks'] if t['status'] == 'assigned']
available_tasks = [t for t in data['tasks'] if t['status'] == 'available']

print('=== STRATEGIC ANALYSIS ===\n')
print('ASSIGNED TASKS (highest priority for completion):')
for task in assigned_tasks:
    chain = get_unlock_chain(task['task_id'], data['tasks'])
    print(f"  {task['task_id']}: {task['title']}")
    print(f"    Would unlock {len(chain)} tasks: {chain}")
    print()

print('\nZERO-DEPENDENCY AVAILABLE TASKS (highest priority next):')
zero_dep = [t for t in available_tasks if not t.get('dependencies', [])]
print(f"  Count: {len(zero_dep)}")
if zero_dep:
    for task in zero_dep[:5]:
        print(f"    {task['task_id']}: {task['title']}")
