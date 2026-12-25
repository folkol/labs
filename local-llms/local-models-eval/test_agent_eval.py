import json
import unittest
from unittest.mock import patch, Mock

import agent_eval as agent


def call(name, **args):
    return {'id': name, 'type': 'function', 'function': {'name': name, 'arguments': json.dumps(args)}}


def scripted(*answers):
    responses = iter(answers)

    def ask(messages, tools):
        answer = next(responses)
        if isinstance(answer, str):
            return {'content': answer}, 'stop', 0
        return {'tool_calls': answer}, 'tool_calls', 0
    return ask


class AgentTasks(unittest.TestCase):
    def test_lookup_requires_three_dependent_calls(self):
        steps = [[call('find_build', branch='stable-7')], [call('get_manifest', build='b891')],
                 [call('get_owner', component='tile-sync')]]
        ok, trace, _ = agent.interactive('tools', scripted(*steps, 'violet-ops'), None)
        self.assertTrue(ok)
        self.assertEqual(len(trace), 3)
        for answer in ('violet-ops', [call('find_build', branch='main')], steps[0]+steps[1]):
            self.assertFalse(agent.interactive('tools', scripted(answer), None)[0])

    @patch('agent_eval.check')
    def test_recovery_requires_failure_feedback_then_retest(self, check):
        run = [call('run_tests')]
        write = [call('write_file', path='billing.py', content='fixed')]
        for steps in ([write], [run+write], [run, write, 'DONE']):
            check.return_value = 'wrong amount'
            self.assertFalse(agent.interactive('recovery', scripted(*steps), None)[0])
        check.side_effect = ['wrong amount', 'PASS', 'PASS']
        self.assertTrue(agent.interactive('recovery', scripted(run, write, run, 'DONE'), None)[0])

    @patch('agent_eval.check')
    def test_repo_hidden_failure_and_path_restriction(self, check):
        read = [call('read_file', path=p) for p in ('parse.py', 'render.py')]
        write = [call('write_file', path=p, content='pass') for p in ('parse.py', 'render.py', '../outside')]
        check.side_effect = ['PASS', 'wrong output']
        ask = scripted(read, write, [call('run_tests')], 'DONE')
        ok, _, detail = agent.interactive('repository', ask, 'image')
        self.assertFalse(ok)
        self.assertEqual(detail, 'hidden checks failed')
        self.assertEqual(set(check.call_args.args[1]), set(agent.REPO))
        self.assertEqual(check.call_args.args[2], agent.PRIVATE)

    @patch('agent_eval.check', return_value='PASS')
    @patch('agent_eval.requests.post')
    def test_long_prompt_must_reach_target_and_run_checks(self, post, check):
        post.return_value.json.return_value = {'tokens': [1]*32768}
        ask = Mock(return_value=({'content': '```python\ndef route(x): return 1\n```'}, 'stop', 32780))
        ok, trace, _ = agent.long_code(32768, 'http://localhost/v1', ask, 'image')
        self.assertTrue(ok)
        self.assertEqual(trace, [{'prompt_tokens': 32780}])
        self.assertEqual(check.call_args.args[1]['solution.py'], 'def route(x): return 1')
        self.assertEqual(ask.call_args.args[0][0]['content'].count('Route AZURE:'), 3)
        ask.return_value = ({'content': 'pass'}, 'stop', 4096)
        with self.assertRaises(RuntimeError):
            agent.long_code(32768, 'http://localhost/v1', ask, 'image')

    @patch('agent_eval.subprocess.run')
    def test_sandbox_does_not_send_expected_answers_or_mount_host(self, run):
        run.return_value = Mock(returncode=0, stdout=json.dumps([0, '[7]']))
        self.assertNotEqual(agent.check('image', {'a.py': 'pass'}, [('1+6', 12345)]), 'PASS')
        args = run.call_args.args[0]
        self.assertEqual(args[args.index('--network')+1], 'none')
        self.assertIn('--read-only', args)
        self.assertNotIn('-v', args)
        self.assertNotIn('12345', run.call_args.kwargs['input'])
        run.return_value = Mock(returncode=125, stderr='docker unavailable')
        with self.assertRaises(RuntimeError):
            agent.check('image', {}, [])
