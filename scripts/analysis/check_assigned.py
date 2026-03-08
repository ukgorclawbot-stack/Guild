import json
data = json.load(open(r'c:\Dev library\AaroneousAutomationSuite\.kiro\specs\meta-learning-architecture\guild_state.json'))
for task_id in ['AAS-241', 'AAS-228', 'AD-111']:
    t = next((t for t in data['tasks'] if t['task_id'] == task_id), None)
    if t:
        print(f'{task_id}: {t["status"]} - {t["title"]}')
        print(f'  Agent: {t.get("assigned_agent")}')
        print(f'  Deps: {t.get("dependencies", [])}')
        print()
