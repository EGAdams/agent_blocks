<?php
declare(strict_types=1);

// Failure notices (2026-12-09 brief "Supervisor Notifications and Shared LanceDB Operational Memory").
// Required by run_tests.php; uses its World, test(), eq() and ok(), alert_tests.php's alertsNow/alertOf/
// resolvedOf/auditCount/alertRows, printer_tests.php's claimTask, and scanner_tests.php's tool().
//
// The 2026-12 failure these replay: the Notes and Machine Supervisor workers refused a plain-English prompt
// ("a notes task is JSON, e.g. ..."), the task sat failed, and EG found it on the dashboard. Now:
//   - a prompt that cannot fit its agent's contract is refused in the submit reply, before it is queued;
//   - a task a worker refuses or fails anyway raises an alert for the client that sent it, with the job, agent,
//     machine, error, times and what to do, carried on that client's next tool reply;
//   - reading the failed result is the notice delivered: the alert is settled and never raised again;
//   - /monitor/failures hands each failure, and the success that followed it, to Failure Triage's lessons.

namespace AgentBridge\Tests;

use AgentBridge\MonitorAuthenticator;
use AgentBridge\PromptContracts;

function noticeWorld(array $more = []): World
{
    return new World($more + [
        'alert_viewers' => ['test client'],
        'agents' => [
            ['name' => 'codex', 'display_name' => 'Codex', 'description' => 'reads code',
             'operations' => ['inspect', 'explain', 'search_memory'], 'workspaces' => ['agent_blocks']],
            ['name' => 'notes', 'display_name' => 'Notes', 'description' => 'EG\'s notes',
             'operations' => ['inspect'], 'workspaces' => ['notes']],
        ],
    ]);
}

function notesTask(string $prompt, array $extra = []): array
{
    return $extra + ['schema_version' => '1.0', 'task_type' => 'agent_task', 'agent' => 'notes', 'workspace' => 'notes',
                     'operation' => 'inspect', 'approval_mode' => 'read_only', 'prompt' => $prompt];
}

const NOTES_REFUSAL = 'refused by the worker: a notes task is JSON, e.g. {"notes": "list"} | {"notes": "read", "id": "<filename>"}';

/** Submits, claims and finishes one notes task the way the worker would; returns its id. */
function finishedNotes(World $w, string $prompt, bool $ok, string $summary, array $extra = []): string
{
    $r = $w->call('POST', '/tasks', $w->client, notesTask($prompt, $extra));
    eq(201, $r->status, 'submit ' . json_encode($r->json));
    $id = $r->json['task_id'];
    list(, $lease) = claimTask($w, $id);
    eq(200, $w->call('POST', "/worker/tasks/$id/complete", $w->worker,
                     ['lease_token' => $lease, 'ok' => $ok, 'summary' => $summary, 'body' => $summary,
                      'performer' => 'notes', 'details' => []])->status, 'complete');
    return $id;
}

function tasksFor(World $w, string $agent): int
{
    $stmt = $w->pdo->prepare('SELECT COUNT(*) FROM tasks WHERE agent = ?');
    $stmt->execute([$agent]);
    return (int) $stmt->fetchColumn();
}

function keyRows(World $w, string $like): int
{
    $stmt = $w->pdo->prepare('SELECT COUNT(*) FROM alerts WHERE dedupe_key LIKE ?');
    $stmt->execute([$like]);
    return (int) $stmt->fetchColumn();
}

function bridgeAlertsText(array $toolResult): string
{
    $texts = array_map(function ($c) { return (string) ($c['text'] ?? ''); }, $toolResult['content']);
    return implode("\n", $texts);
}

// ---- the contract, pure ---------------------------------------------------------------------------------------

test('contract: only the shape the worker checks first is checked, and an agent with no contract is never refused', function () {
    $c = new PromptContracts(PromptContracts::defaults());
    eq(null, $c->problem(['agent' => 'notes', 'prompt' => '{"notes": "list"}']));
    eq(null, $c->problem(['agent' => 'notes', 'prompt' => '{"notes": "no_such_op"}']), 'the worker names unknown operations');
    eq(null, $c->problem(['agent' => 'codex', 'prompt' => 'Explain the gateway.']), 'codex takes prose');
    eq(null, $c->problem(['agent' => 'machine-supervisor', 'prompt' => '{"supervisor": "status", "machine": "SQMC"}']));
    foreach (['List my notes please.', '', '["notes"]', '{"note": "list"}', '{"notes": 3}', '{}', '42'] as $bad) {
        $p = $c->problem(['agent' => 'notes', 'prompt' => $bad]);
        ok($p !== null && strpos($p, '{"notes": "list"}') !== false && strpos($p, 'Nothing was queued') !== false,
           'refused with the example: ' . var_export($bad, true));
    }
    $p = $c->problem(['agent' => 'machine-supervisor', 'prompt' => 'How is SQMC doing?']);
    ok(strpos($p, '{"supervisor": "status", "machine": "SQMC"}') !== false, $p);
    eq(null, (new PromptContracts([]))->problem(['agent' => 'notes', 'prompt' => 'anything']), 'contracts are config');
});

// ---- acceptance 1, 4, 6: a malformed request, before anything runs ------------------------------------------------

test('contract: plain English to notes is refused in the reply, nothing is queued, one record, and the fix goes through once', function () {
    $w = noticeWorld();
    $bad = notesTask('Please list my notes.', ['idempotency_key' => 'k-notes-1']);
    $r = $w->call('POST', '/tasks', $w->client, $bad);
    eq(422, $r->status);
    eq('prompt_contract', $r->json['error']['code'] ?? $r->json['error'] ?? null, json_encode($r->json));
    ok(strpos(json_encode($r->json), '{\"notes\": \"list\"}') !== false, 'names the shape: ' . json_encode($r->json));
    eq(0, tasksFor($w, 'notes'), 'nothing queued, so nothing can run');
    eq(1, keyRows($w, 'contract:%'), 'the refusal is on record');
    eq(422, $w->call('POST', '/tasks', $w->client, $bad)->status, 'the same mistake again');
    eq(1, keyRows($w, 'contract:%'), 'one record for one mistake');
    eq(null, alertOf(alertsNow($w), 'prompt_contract'), 'the reply was the notice: it is not shown again');

    $good = $w->call('POST', '/tasks', $w->client, notesTask('{"notes": "list"}', ['idempotency_key' => 'k-notes-1']));
    eq(201, $good->status, 'the corrected prompt may reuse the key, because nothing was stored');
    $again = $w->call('POST', '/tasks', $w->client, notesTask('{"notes": "list"}', ['idempotency_key' => 'k-notes-1']));
    eq(200, $again->status);
    eq(true, $again->json['replayed'], 'a resend replays the queued task');
    eq(1, tasksFor($w, 'notes'), 'queued exactly once');
});

test('contract: through MCP, the refusal is the submit_agent_task result, and codex prose is untouched', function () {
    $w = noticeWorld();
    $r = tool($w, 'submit_agent_task', ['agent' => 'notes', 'workspace' => 'notes', 'operation' => 'inspect',
                                         'prompt' => 'What is blinking in the deed note?']);
    eq(true, $r['isError']);
    ok(strpos(bridgeAlertsText($r), 'prompt_contract: the notes agent takes a JSON object') === 0, bridgeAlertsText($r));
    eq(0, tasksFor($w, 'notes'));
    $ok = tool($w, 'submit_agent_task', ['agent' => 'codex', 'workspace' => 'agent_blocks', 'operation' => 'explain',
                                          'prompt' => 'Explain the gateway.']);
    eq(false, $ok['isError'], 'an agent with no contract is not checked');
});

// ---- acceptance 1 and 6: a refusal by the worker, after it ran ------------------------------------------------

test('rejected: a worker refusal raises one alert for its sender with job, agent, machine, error, times and the fix', function () {
    $w = noticeWorld();
    alertsNow($w);                                   // the watch is installed: failures from here on are news
    $w->clock->t += 5;
    // a prompt that fits the contract but not the worker (an unknown operation), refused once it ran
    $id = finishedNotes($w, '{"notes": "summarise"}', false, NOTES_REFUSAL);
    $snap = alertsNow($w);
    $a = alertOf($snap, 'task_rejected', $id);
    ok($a !== null, 'raised: ' . json_encode($snap['alerts']));
    ok(strpos($a['problem'], $id) !== false || $a['task_id'] === $id, 'names the job');
    ok(strpos($a['problem'], 'test worker') !== false, 'names the machine: ' . $a['problem']);
    ok(strpos($a['problem'], 'a notes task is JSON') !== false, 'carries the error');
    ok(strpos($a['recommended_action'], 'new idempotency_key') !== false
       && strpos($a['recommended_action'], 'Never resend it unchanged') !== false, $a['recommended_action']);
    eq('notes', $a['details']['agent']);
    eq('test worker', $a['details']['machine']);
    eq('w1', $a['details']['worker_id']);
    eq(1000005, $a['details']['failed_at']);
    eq('acknowledged', $a['stays_until']);

    $next = tool($w, 'list_available_agents');
    ok(strpos(bridgeAlertsText($next), $id) !== false, 'carried on the sender\'s next tool reply');
    alertsNow($w);
    $w->clock->t += 3600;
    alertsNow($w);
    eq(1, keyRows($w, 'failed:' . $id), 'one alert, however often the watch looks');
});

test('rejected: an ordinary failure says where it failed and to read the result', function () {
    $w = noticeWorld();
    alertsNow($w);
    $id = finishedNotes($w, '{"notes": "list"}', false, 'the dashboard Notes interface answered 503');
    $a  = alertOf(alertsNow($w), 'task_failed', $id);
    ok($a !== null && strpos($a['problem'], 'failed on test worker: the dashboard Notes interface answered 503') !== false,
       json_encode($a));
    ok(strpos($a['recommended_action'], "get_agent_task_result ($id)") !== false, $a['recommended_action']);
});

// ---- delivery: reading the result is the notice -----------------------------------------------------------------

test('delivered: the sender reading the failed result settles its alert, once, and it is never raised again', function () {
    $w = noticeWorld();
    alertsNow($w);
    $id = finishedNotes($w, '{"notes": "summarise"}', false, NOTES_REFUSAL);
    ok(alertOf(alertsNow($w), 'task_rejected', $id) !== null, 'raised first');

    eq(404, $w->call('GET', "/tasks/$id/result", $w->client2)->status, 'another client cannot read it');
    ok(alertOf(alertsNow($w), 'task_rejected', $id) !== null, 'so it is still open');

    $read = tool($w, 'get_agent_task_result', ['task_id' => $id]);
    eq(false, $read['ok'] ?? $read['structuredContent']['ok'], 'the result says it failed');
    eq(false, strpos(bridgeAlertsText($read), 'BRIDGE ALERTS'), 'and is not followed by an alert about itself');
    $snap = alertsNow($w);
    eq(null, alertOf($snap, 'task_rejected', $id));
    eq('delivered in the task result', resolvedOf($snap, 'task_rejected', $id)['resolution'] ?? null, json_encode($snap));
    eq(1, auditCount($w, 'alert.delivered'));

    tool($w, 'get_agent_task_result', ['task_id' => $id]);
    $w->clock->t += 86400;
    alertsNow($w);
    eq(1, auditCount($w, 'alert.delivered'), 'delivered once');
    eq(1, keyRows($w, 'failed:' . $id), 'never raised again');
});

test('delivered: a result read before the watch looked still settles it, so it is never raised at all', function () {
    $w = noticeWorld(['watch' => ['refresh_seconds' => 3600]]);
    alertsNow($w);
    $id = finishedNotes($w, '{"notes": "summarise"}', false, NOTES_REFUSAL);
    eq(200, $w->call('GET', "/tasks/$id/result", $w->client)->status);
    eq(1, keyRows($w, 'failed:' . $id), 'written settled');
    eq(null, alertOf(alertsNow($w), 'task_rejected', $id), 'and the next watch pass leaves it settled');
});

test('delivered: a crash is not settled by reading it -- EG acknowledges those', function () {
    $w = noticeWorld();
    alertsNow($w);
    list($id) = $w->running();
    $w->clock->t += 61;
    $w->call('GET', '/worker/tasks/next', $w->worker);
    $w->call('POST', "/worker/tasks/$id/claim", $w->worker, ['worker_id' => 'w1']);
    $w->clock->t += 61;
    $w->call('GET', '/worker/tasks/next', $w->worker);
    ok(alertOf(alertsNow($w), 'task_crashed', $id) !== null, 'crashed');
    $w->call('GET', "/tasks/$id/result", $w->client);
    ok(alertOf(alertsNow($w), 'task_crashed', $id) !== null, 'still open after the read');
});

// ---- no flood, no double report ------------------------------------------------------------------------------

test('history: failures from before this was installed are not replayed as alerts', function () {
    $w  = noticeWorld();
    $id = finishedNotes($w, '{"notes": "summarise"}', false, NOTES_REFUSAL);
    $w->pdo->exec("DELETE FROM watch_meta WHERE name = 'task_failures_since'");     // as on the live gateway today
    $w->clock->t += 60;
    eq(null, alertOf(alertsNow($w), 'task_rejected', $id));
    eq(0, keyRows($w, 'failed:' . $id));
    $later = finishedNotes($w, '{"notes": "summarise", "id": "x"}', false, NOTES_REFUSAL);
    ok(alertOf(alertsNow($w), 'task_rejected', $later) !== null, 'the next one is news');
});

test('history: a task inside a supervised request is left to RequestWatch, which reports the request', function () {
    $w = noticeWorld();
    alertsNow($w);
    $id = finishedNotes($w, '{"notes": "summarise"}', false, NOTES_REFUSAL);
    $w->pdo->prepare('INSERT INTO request_tasks (task_id, request_id, linked_at) VALUES (?, ?, ?)')
           ->execute([$id, 'rq_000000000000000000000001', $w->clock->t]);
    eq(null, alertOf(alertsNow($w), 'task_rejected', $id));
});

// ---- acceptance 2, 3, 5: the record the lessons are built from ----------------------------------------------------

test('monitor: /monitor/failures gives each failure, its notice, and the later success that verifies the fix', function () {
    $w     = noticeWorld();
    $watch = MonitorAuthenticator::issue($w->pdo, $w->ids, $w->clock, 'failure triage')['token'];
    alertsNow($w);
    eq(422, $w->call('POST', '/tasks', $w->client, notesTask('Please list my notes.'))->status);
    $id = finishedNotes($w, '{"notes": "summarise"}', false, NOTES_REFUSAL);
    tool($w, 'get_agent_task_result', ['task_id' => $id]);

    $feed = $w->call('GET', '/monitor/failures', $watch);
    eq(200, $feed->status);
    eq(2, count($feed->json['failures']), json_encode($feed->json));
    $byKind = [];
    foreach ($feed->json['failures'] as $f) { $byKind[$f['kind']] = $f; }
    $rej = $byKind['task_rejected'];
    eq($id, $rej['task_id']);
    eq('test client', $rej['client']);
    eq(['notes', 'inspect', 'notes', 'test worker'], [$rej['agent'], $rej['operation'], $rej['workspace'], $rej['machine']]);
    eq('delivered', $rej['notice']['state']);
    eq(null, $rej['later_success'], 'not fixed yet');
    eq('gateway', $byKind['prompt_contract']['machine']);
    eq('delivered', $byKind['prompt_contract']['notice']['state']);
    eq(false, strpos(json_encode($feed->json), 'summarise'), 'never a prompt');

    $w->clock->t += 30;
    $fixed = finishedNotes($w, '{"notes": "list"}', true, 'listed 12 notes');
    $feed  = $w->call('GET', '/monitor/failures', $watch)->json['failures'];
    foreach ($feed as $f) {
        eq($fixed, $f['later_success']['task_id'] ?? null, $f['kind'] . ' verified by the corrected task');
    }
    eq(2, count($w->call('GET', '/monitor/failures', $watch, null, ['since' => (string) ($w->clock->t - 31)])->json['failures'])
          + count($w->call('GET', '/monitor/failures', $watch, null, ['since' => (string) ($w->clock->t + 1)])->json['failures']),
       'since bounds the window');
    eq(401, $w->call('GET', '/monitor/failures', $w->client)->status, 'a client token is not a monitor token');
});
