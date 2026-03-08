import json

data = json.load(open(r'c:\Dev library\AaroneousAutomationSuite\.kiro\specs\meta-learning-architecture\guild_state.json'))

# Check what's blocking the most tasks
dep_blocking = {}
for task in data['tasks']:
    if task['status'] in ['available', 'blocked']:
        for dep in task.get('dependencies', []):
            if dep not in dep_blocking:
                dep_blocking[dep] = []
            dep_blocking[dep].append(task['task_id'])

# Find most impactful completions
blocking_sorted = sorted(dep_blocking.items(), key=lambda x: len(x[1]), reverse=True)
print('Top blockers (incomplete tasks blocking most others):')
for task_id, blocked in blocking_sorted[:15]:
    # Check if this task is completed or available
    task = next((t for t in data['tasks'] if t['task_id'] == task_id), None)
    if task:
        status = task['status']
        print(f'  {task_id} ({status}): blocks {len(blocked)} tasks')
        if len(blocked) <= 5:
            print(f'    Blocks: {blocked}')
