import json

data = json.load(open(r'c:\Dev library\AaroneousAutomationSuite\.kiro\specs\meta-learning-architecture\guild_state.json'))

# Count by status
statuses = {}
for task in data['tasks']:
    status = task['status']
    statuses[status] = statuses.get(status, 0) + 1

print('Task Status Summary:')
for status, count in sorted(statuses.items()):
    print(f'  {status}: {count}')

# Find tasks with smallest dependency count
available_tasks = [t for t in data['tasks'] if t['status'] == 'available']
if available_tasks:
    available_tasks_sorted = sorted(available_tasks, key=lambda x: len(x.get('dependencies', [])))
    print(f'\nTop 10 most accessible available tasks (fewest dependencies):')
    for task in available_tasks_sorted[:10]:
        deps = task.get('dependencies', [])
        title = task['title'][:50]
        print(f'  {task["task_id"]}: {len(deps)} deps - {title}')
        if deps:
            print(f'    Depends on: {deps}')
