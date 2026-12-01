"""Fail closed on a private response and on a network outage that also hides Dad's own service."""
import unittest
from dad_home.isolation_check import HttpProbeResult, IsolationCheck

class Probe:
    def __init__(self, statuses): self.statuses = statuses
    def status(self, label, url): return HttpProbeResult(label=label, status=self.statuses[label])

class IsolationAcceptance(unittest.TestCase):
    def check(self, statuses):
        ctx = {}
        for step in IsolationCheck(Probe(statuses), {'private': 'private-url'}, {'own': 'own-url'}).steps(): step.act(ctx)
        return ctx
    def test_private_denied_own_healthy(self):
        self.assertEqual(len(self.check({'private': 401, 'own': 200})['data']['checks']), 2)
    def test_private_response_fails(self):
        with self.assertRaises(RuntimeError): self.check({'private': 200, 'own': 200})
    def test_general_network_outage_is_not_a_pass(self):
        with self.assertRaises(RuntimeError): self.check({'private': 0, 'own': 0})
