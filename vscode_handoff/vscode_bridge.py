"""VS Code entry point for ADEH's existing task transition controller."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ADEH'))
from local_delegate import bridge, engine, supervisor


def main():
    try:
        packet = json.load(sys.stdin)
        if packet.get('op') == 'approve' and not (engine.CONFIG['enabled'] and engine.CONFIG['auto_switch']):
            print(json.dumps({'manual': True}))
            return
        if packet.get('op') == 'reserve':
            with supervisor.database() as db:
                state = supervisor.fetch(db, packet['plan'])
                if state['status'] != 'ready' or state['profile'] != engine.identity():
                    print(json.dumps({'error': 'Plan is stale or the Act profile changed.'}))
                    return
                state['owner'] = supervisor.digest(packet['session'])
                supervisor.store(db, state)
            print(json.dumps({'reserved': True}))
            return
        if packet.get('op') == 'approve':
            with supervisor.database() as db:
                state = supervisor.fetch(db, packet['plan'])
            if state.get('owner') != supervisor.digest(packet['session']):
                print(json.dumps({'error': 'Plan was not bound to this Cline task. Ask Plan to call act_plan again.'}))
                return
            if state['status'] != 'ready' or state['profile'] != engine.identity():
                print(json.dumps({'error': 'Plan is stale or the Act profile changed. Create a new plan.'}))
                return
        result = bridge.transition(packet)
        if packet.get('op') in ('approve', 'return') and result.get('mode') == 'act':
            with supervisor.database() as db:
                result['brief'] = supervisor.fetch(db, packet['plan'])['brief']
        print(json.dumps(result))
    except Exception:
        print('{}')


if __name__ == '__main__':
    main()
