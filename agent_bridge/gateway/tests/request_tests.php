<?php
declare(strict_types=1);

// Request supervision (RequestWatch.php). Required by run_tests.php after
// alert_tests.php; uses its helpers. The first test is the incident of
// 2026-11-10 as it happened: EG asked for two PDFs to be printed, neither was in
// the print outbox, the documents were not finished, ChatGPT made three
// printer_list checks and no print job was ever created. No printer is touched
// and nothing is printed: the worker side is played by claim/complete calls.

namespace AgentBridge\Tests;

use AgentBridge\Bootstrap;
use AgentBridge\RequestPolicy;

const SCAN_ONLY_OUTBOX = ['printer' => 'discover', 'default' => 'hp_8120e', 'recent' => [],
    'printers' => [['printer_id' => 'hp_8120e', 'name' => 'HPI297BEA (HP OfficeJet 8120e series)', 'driver' => 'HP',
                    'is_default' => true, 'status' => 'normal', 'shared' => false]],
    'documents' => [['document_id' => 'doc_00000000000000a1', 'name' => 'scan_01M6HWS6TJ6JD4QDGBQ8GP49WB.pdf',
                     'mime' => 'application/pdf', 'bytes' => 9000, 'sha256' => 'x', 'pages' => 1, 'modified_at' => 'Nov 3']]];

function reqTool(World $w, string $name, array $args = [], ?string $token = null): array
{
    $r = tool($w, $name, $args, $token);
    eq(false, $r['isError'], $name . ': ' . ($r['content'][0]['text'] ?? ''));
    return $r['structuredContent'];
}

test('request: structured Sheila operations match three distinct acceptance results', function () {
    $now = 1796172439;
    $request = ['state' => 'open', 'id' => 'rq_sheila', 'created_at' => $now, 'last_progress_at' => $now,
                'blocked_on' => '', 'blocked_owner' => '', 'progress_note' => '', 'client_label' => 'EG'];
    $tasks = [];
    $deliverables = [];
    foreach (['status' => ['sheila' => 'status'],
              'run_adw:sheila_selftest' => ['sheila' => 'run_adw', 'adw' => 'sheila_selftest'],
              'message' => ['sheila' => 'message', 'text' => 'Sheila status selftest acceptance']] as $key => $prompt) {
        $deliverables[] = ['key' => $key, 'label' => ucfirst($key), 'agent' => 'sheila',
                           'operation' => 'inspect', 'match' => 'sheila:' . $key];
        $tasks[] = ['id' => $key, 'agent' => 'sheila', 'operation' => 'inspect', 'state' => 'succeeded',
                    'attempts' => 1, 'created_at' => $now + count($tasks), 'prompt' => json_encode($prompt)];
    }
    $request['deliverables'] = json_encode($deliverables);
    $policy = new RequestPolicy();
    $pending = $policy->assess($request, array_slice($tasks, 0, 2), null, $now);
    eq('missing', $pending['deliverables'][2]['status']);
    $complete = $policy->assess($request, $tasks, null, $now);
    eq(true, $complete['complete']);
    eq(['status', 'run_adw:sheila_selftest', 'message'], array_column($complete['deliverables'], 'task_id'));
    $deliverables[2]['post_office_reply'] = true;
    $request['deliverables'] = json_encode($deliverables);
    eq('unconfirmed', $policy->assess($request, $tasks, null, $now)['deliverables'][2]['status']);
    $correlation = '20261202T013247Z_16986e3e_from_request-supervisor';
    $tasks[2]['result_details'] = json_encode(['post_office_correlation_id' => $correlation,
                                              'post_office_reply_id' => $correlation . '_reply']);
    eq(true, $policy->assess($request, $tasks, null, $now)['complete']);
});

function deedRequest(World $w, array $extra = []): array
{
    return reqTool($w, 'request_open', $extra + [
        'title' => 'Print the Final PR Deed of Distribution and the Final Affidavit of Identity on the HP OfficeJet 8120e',
        'agents' => ['printer'], 'idempotency_key' => 'deed-and-affidavit',
        'deliverables' => [['label' => 'Final PR Deed of Distribution', 'agent' => 'printer', 'operation' => 'print', 'match' => 'deed'],
                           ['label' => 'Final Affidavit of Identity', 'agent' => 'printer', 'operation' => 'print', 'match' => 'affidavit']]]);
}

function requestAlert(World $w, string $kind, string $requestId): ?array
{
    foreach (alertsNow($w)['alerts'] as $a) {
        if ($a['kind'] === $kind && ($a['details']['request_id'] ?? null) === $requestId) {
            return $a;
        }
    }
    return null;
}

function requestEvents(World $w, string $id): array
{
    $stmt = $w->pdo->prepare('SELECT event FROM request_events WHERE request_id = ? ORDER BY seq');
    $stmt->execute([$id]);
    return $stmt->fetchAll(\PDO::FETCH_COLUMN);
}

/** printer_list once, then the worker answers the discovery with the given outbox. */
function discoverOutbox(World $w, array $details): void
{
    $first = tool($w, 'printer_list')['structuredContent'];
    if (!$first['ready']) {
        list(, $lease) = claimTask($w, $first['task_id']);
        completeTask($w, $first['task_id'], $lease, $details);
    }
}

test('request regression 2026-11-10: two PDFs asked for, none in the outbox, only status checks, no print -- detected, warned, escalated, prerequisite named', function () {
    $w   = alertWorld();
    $req = deedRequest($w);
    $id  = $req['request_id'];
    eq('queued', $req['phase']);
    discoverOutbox($w, SCAN_ONLY_OUTBOX);                  // printer_list #1 (16:01:32), answered by the worker
    $w->clock->t += 31;
    tool($w, 'printer_list');                              // #2
    eq('queued', reqTool($w, 'request_status', ['request_id' => $id])['phase'], 'a status check is not assignment');
    alertsNow($w);
    ok(in_array('not_assigned', requestEvents($w, $id), true), 'not assigned within 30 s is recorded');
    eq(null, requestAlert($w, 'request_stalled', $id), 'no visible warning before 2 min');
    $w->clock->t += 90;                                    // 2 min since the request
    tool($w, 'printer_list');                              // #3: still a check, still not progress
    alertsNow($w);
    ok(in_array('no_progress', requestEvents($w, $id), true), 'no progress at 2 min');
    $a = requestAlert($w, 'request_stalled', $id);
    ok($a !== null, 'a visible warning at 2 min');
    eq('notice', $a['severity']);
    ok(strpos($a['problem'], 'no document matching "deed" is in the print outbox') !== false, 'names the missing deed: ' . $a['problem']);
    ok(strpos($a['problem'], 'no document matching "affidavit" is in the print outbox') !== false, 'names the missing affidavit');
    ok(strpos($a['problem'], 'scan_01M6HWS6TJ6JD4QDGBQ8GP49WB.pdf') !== false, 'says what the outbox does hold');
    ok(strpos($a['problem'], 'Status checks and polls do not count') !== false, 'says checks are not progress');
    $w->clock->t += 60;                                    // 3 min
    $a = requestAlert($w, 'request_stalled', $id);
    eq('escalated', $a['severity'], 'escalated at 3 min');
    $events = requestEvents($w, $id);
    foreach (['opened', 'not_assigned', 'no_progress', 'warning', 'timed_out', 'escalated'] as $e) {
        ok(in_array($e, $events, true), "event $e recorded");
    }
    eq(1, count(array_keys($events, 'escalated')), 'escalated once per stall, however often the watch runs');
    $status = reqTool($w, 'request_status', ['request_id' => $id]);
    eq('open', $status['state']);
    eq('escalated', $status['timer']);
    eq(2, count($status['pending']));
    eq(0, printTasks($w), 'nothing was printed by the supervisor');
    ok(count($status['child_tasks']) >= 1 && $status['child_tasks'][0]['status_check'], 'the discovery is a linked status check');
    // the alert reaches ChatGPT on its next tool result, whatever the tool
    $text = implode("\n", array_column(tool($w, 'printer_list')['content'], 'text'));
    ok(strpos($text, 'BRIDGE ALERTS') !== false && strpos($text, $id) !== false, 'the stalled request rides on the next reply');
});

test('request: a status-check loop with no request is an alert of its own, and opening a request ends it', function () {
    $w = alertWorld();
    discoverOutbox($w, SCAN_ONLY_OUTBOX);
    tool($w, 'printer_list');
    eq(null, alertOf(alertsNow($w), 'status_loop'), 'two checks are not a loop');
    tool($w, 'printer_list_documents');
    $a = alertOf(alertsNow($w), 'status_loop');
    ok($a !== null, 'three checks and no action is a loop');
    ok(strpos($a['problem'], 'without submitting anything or opening a request') !== false, $a['problem']);
    deedRequest($w);
    eq(null, alertOf(alertsNow($w), 'status_loop'), 'an open request accounts for the checks');
});

test('request: a declared blocker is visible at once, owned, escalates, and clearing it resets the timer', function () {
    $w   = alertWorld();
    $req = deedRequest($w, ['blocked_on' => 'Both documents are drafts (deed: "DRAFT - FOR REVIEW ONLY"); the final PDFs are not in the print outbox',
                            'blocked_owner' => 'EG']);
    eq('blocked', $req['phase']);
    eq('EG', $req['responsible']);
    $a = requestAlert($w, 'request_blocked', $req['request_id']);
    ok($a !== null && strpos($a['problem'], 'waiting on EG') !== false, 'blocked alert names the owner');
    ok(strpos($a['recommended_action'], 'Never print or resend') !== false, 'never print to clear it');
    $w->clock->t += 600;
    eq('escalated', requestAlert($w, 'request_blocked', $req['request_id'])['severity']);
    $after = reqTool($w, 'request_update', ['request_id' => $req['request_id'], 'clear_blocker' => true]);
    eq('queued', $after['phase']);
    eq(0, $after['since_progress_seconds']);
    eq(null, requestAlert($w, 'request_blocked', $req['request_id']), 'the blocked alert clears with the blocker');
    eq(0, printTasks($w));
});

test('request: completes only on spooler evidence, links the job to the request, and never claims paper', function () {
    $w   = alertWorld();
    $req = reqTool($w, 'request_open', ['title' => 'Print the notary plan', 'agents' => ['printer'],
        'deliverables' => [['label' => 'Deed Notary Plan', 'agent' => 'printer', 'operation' => 'print', 'match' => 'notary plan']]]);
    $id  = $req['request_id'];
    $job = queuePrint($w);
    $st  = reqTool($w, 'request_status', ['request_id' => $id]);
    eq('waiting', $st['phase']);
    ok(strpos($st['responsible'], $job) !== false, 'the printer worker holding the job is responsible');
    eq($job, $st['deliverables'][0]['task_id'], 'the downstream job is linked to the original request');
    list(, $lease) = claimTask($w, $job);
    completeTask($w, $job, $lease, ['printer' => 'print', 'job' => ['job_id' => $job, 'state' => 'submitted_to_spooler']]);
    alertsNow($w);
    $st = reqTool($w, 'request_status', ['request_id' => $id]);
    eq('open', $st['state'], 'handed to the spooler is not done');
    eq('submitted', $st['deliverables'][0]['status']);
    $refused = tool($w, 'request_close', ['request_id' => $id, 'outcome' => 'completed', 'reason' => 'sent it']);
    eq(true, $refused['isError']);
    ok(strpos($refused['content'][0]['text'], 'never completed because something was submitted') !== false, 'refusal says why');
    $check = tool($w, 'printer_get_status', ['job_id' => $job, 'refresh' => true])['structuredContent']['check_task_id'];
    list(, $lease) = claimTask($w, $check);
    completeTask($w, $check, $lease, ['printer' => 'status', 'job' => ['job_id' => $job, 'state' => 'completed_per_spooler']]);
    alertsNow($w);
    $st = reqTool($w, 'request_status', ['request_id' => $id]);
    eq('completed', $st['state']);
    ok(strpos($st['completion_evidence'][0], 'paper output not verified') !== false, 'evidence never claims paper');
    ok(strpos($st['completion_evidence'][0], $job) !== false, 'evidence names the job');
    eq(1, printTasks($w), 'exactly one print');
});

test('request: a second print of the same document is refused; a replay of the same key is not', function () {
    $w   = alertWorld();
    reqTool($w, 'request_open', ['title' => 'Print the plan', 'agents' => ['printer']]);
    $args = ['text' => 'Deed Notary Plan', 'title' => 'Deed Notary Plan', 'confirm' => true, 'idempotency_key' => 'plan-1'];
    $first = tool($w, 'printer_print_text', $args)['structuredContent']['job_id'];
    $replay = tool($w, 'printer_print_text', $args)['structuredContent'];
    eq($first, $replay['job_id']);
    eq(true, $replay['replayed']);
    $dup = tool($w, 'printer_print_text', ['idempotency_key' => 'plan-2'] + $args);
    eq(true, $dup['isError']);
    ok(strpos($dup['content'][0]['text'], 'duplicate_print') !== false, $dup['content'][0]['text']);
    eq(1, printTasks($w));
});

test('request: a crashed worker is recovered by the bounded retry and the recovery is recorded', function () {
    $w   = alertWorld();
    $req = reqTool($w, 'request_open', ['title' => 'Explain the watch', 'agents' => ['codex'],
        'deliverables' => [['label' => 'explanation', 'agent' => 'codex', 'operation' => 'explain']]]);
    $id  = $w->submit(['operation' => 'explain'])->json['task_id'];
    claimTask($w, $id);
    $w->clock->t += 61;                                    // the lease (60 s) lapses: the worker crashed
    poll($w);                                              // the queue requeues it (attempt 2 of 2)
    list(, $lease) = claimTask($w, $id);
    alertsNow($w);
    $st = reqTool($w, 'request_status', ['request_id' => $req['request_id']]);
    eq(1, $st['recovery_attempts']);
    eq('running', $st['phase']);
    eq(200, $w->call('POST', "/worker/tasks/$id/complete", $w->worker,
                     ['lease_token' => $lease, 'ok' => true, 'summary' => 'explained', 'body' => 'x'])->status);
    alertsNow($w);
    eq('completed', reqTool($w, 'request_status', ['request_id' => $req['request_id']])['state']);
});

test('request: a task queued only on the gateway (no worker) is waiting, stalls visibly, and says not to resubmit', function () {
    $w   = alertWorld();
    $req = reqTool($w, 'request_open', ['title' => 'Inspect the repo', 'agents' => ['codex']]);
    $task = $w->submit()->json['task_id'];
    $st  = reqTool($w, 'request_status', ['request_id' => $req['request_id']]);
    eq('waiting', $st['phase']);
    eq($task, $st['child_tasks'][0]['task_id']);
    $w->clock->t += 300;
    $a = requestAlert($w, 'request_stalled', $req['request_id']);
    ok($a !== null && strpos($a['recommended_action'], 'Do not resubmit') !== false, 'waiting request warns without resubmitting');
});

test('request: real progress resets the timer; a repeated note, a poll or a status read does not', function () {
    $w   = alertWorld();
    $req = reqTool($w, 'request_open', ['title' => 'Prepare the affidavit', 'agents' => ['codex']]);
    $id  = $req['request_id'];
    $w->clock->t += 200;
    reqTool($w, 'request_update', ['request_id' => $id, 'progress' => 'checked the plat reference']);
    $w->clock->t += 200;
    reqTool($w, 'request_update', ['request_id' => $id, 'progress' => 'checked the plat reference']);   // same note: a poll
    reqTool($w, 'request_status', ['request_id' => $id]);
    poll($w);
    eq(200, reqTool($w, 'request_status', ['request_id' => $id])['since_progress_seconds']);
    list($task, $lease) = $w->running();
    $w->clock->t += 50;                                    // inside the 60 s lease
    eq(200, $w->call('POST', "/worker/tasks/$task/events", $w->worker,
                     ['lease_token' => $lease, 'kind' => 'progress', 'message' => 'page 2 of 3'])->status);
    alertsNow($w);
    eq(0, reqTool($w, 'request_status', ['request_id' => $id])['since_progress_seconds'], 'a worker event is progress');
});

test('request: history and timers survive a supervisor restart without repeating events', function () {
    $w   = alertWorld();
    $req = deedRequest($w);
    $w->clock->t += 301;
    alertsNow($w);
    $before = requestEvents($w, $req['request_id']);
    // a new gateway process over the same database: everything it knows comes from the tables
    $w->app = Bootstrap::build(['database' => ':memory:', 'lease_seconds' => 60, 'max_attempts' => 2, 'max_body' => 65536,
        'allowed_operations' => ['inspect', 'explain', 'search_memory', 'print', 'print_cancel', 'print_status', 'print_discover'],
        'allowed_modes' => ['read_only', 'device_control'], 'memory_agent' => 'codex', 'memory_workspace' => 'agent_blocks',
        'printer_scopes' => ['test client' => \AgentBridge\PrinterScopes::ALL], 'alert_viewers' => ['test client']],
        $w->pdo, $w->clock, new FakeIds());
    alertsNow($w);
    eq($before, requestEvents($w, $req['request_id']), 'no event repeated after the restart');
    $w->clock->t += 300;
    eq('escalated', requestAlert($w, 'request_stalled', $req['request_id'])['severity'], 'the 10-minute escalation still comes');
    eq('open', reqTool($w, 'request_status', ['request_id' => $req['request_id']])['state']);
});

test('request: open is idempotent, close needs a reason, other clients cannot see it, and a closed request stays closed', function () {
    $w   = alertWorld();
    $a   = deedRequest($w);
    $b   = deedRequest($w);
    eq($a['request_id'], $b['request_id']);
    eq(true, $b['replayed']);
    eq(true, tool($w, 'request_close', ['request_id' => $a['request_id'], 'outcome' => 'cancelled', 'reason' => ''])['isError']);
    $closed = reqTool($w, 'request_close', ['request_id' => $a['request_id'], 'outcome' => 'cancelled',
                                            'reason' => 'EG: the documents are still drafts']);
    eq('cancelled', $closed['state']);
    eq(true, tool($w, 'request_update', ['request_id' => $a['request_id'], 'progress' => 'x'])['isError']);
    eq(null, requestAlert($w, 'request_stalled', $a['request_id']));
    ok(!in_array('request_open', toolNames($w, $w->client2), true), 'request tools are EG\'s identities only');
    $snap = alertsNow($w);
    eq($a['request_id'], $snap['requests']['recently_closed'][0]['request_id'], 'the dashboard sees it closed');
    eq(120, $snap['requests']['thresholds']['warn_seconds']);
    eq(180, $snap['requests']['thresholds']['escalate_seconds']);
});

test('request policy: thresholds are configurable and status operations never count as progress', function () {
    $p = new RequestPolicy(['warn_seconds' => 60, 'escalate_seconds' => 120]);
    $req = ['id' => 'rq_x', 'title' => 't', 'client_label' => 'c', 'state' => 'open', 'phase' => 'queued', 'blocked_on' => null,
            'blocked_owner' => null, 'progress_note' => null, 'created_at' => 0, 'last_progress_at' => 0, 'deliverables' => '[]'];
    $check = ['id' => 't1', 'agent' => 'printer', 'operation' => 'print_discover', 'state' => 'succeeded', 'attempts' => 1,
              'max_attempts' => 2, 'prompt' => 'discover', 'created_at' => 100, 'last_event_at' => 100, 'last_error' => null];
    $a = $p->assess($req, [$check], null, 130);
    eq(0, $a['progress_at']);
    eq('escalated', $a['timer']);
    eq(2, $a['candidates']['request_stalled:rq_x']['level']);
});

test('request REST: Toyota opens, blocks, reads and closes a request without MCP; a worker token cannot', function () {
    $w  = alertWorld();
    $r  = $w->call('POST', '/requests', $w->client, ['title' => 'Scan the receipts', 'agents' => ['codex'],
                                                    'blocked_on' => 'EG has not put them on the scanner', 'blocked_owner' => 'EG']);
    eq(201, $r->status);
    $id = $r->json['request_id'];
    eq('blocked', $w->call('GET', "/requests/$id", $w->client)->json['phase']);
    eq(200, $w->call('POST', "/requests/$id/update", $w->client, ['clear_blocker' => true])->status);
    eq(1, count($w->call('GET', '/requests', $w->client)->json['requests']));
    eq('cancelled', $w->call('POST', "/requests/$id/close", $w->client, ['outcome' => 'cancelled', 'reason' => 'EG changed his mind'])->json['state']);
    eq(403, $w->call('GET', '/requests', $w->worker)->status);
    eq(403, $w->call('GET', '/requests', $w->client2)->status);
    eq(405, $w->call('DELETE', "/requests/$id", $w->client)->status);
});

// 2026-11-17: a request to fix Notes PDF printing was declared blocked by the failure of a
// task about Meijer receipts. Same client, same agent, same operation, and the deliverable
// carried no match -- so it claimed the first unrelated task it saw and wore its failure.
test('request: an unrelated task of the same client, agent and operation does not fail a deliverable', function () {
    $w   = alertWorld();
    $req = reqTool($w, 'request_open', ['title' => 'Fix Notes deed PDF Print workflow', 'agents' => ['codex'],
        'deliverables' => [['label' => 'Diagnose and correct Notes attachment PDF printing',
                            'agent' => 'codex', 'operation' => 'explain']]]);
    $other = $w->submit(['operation' => 'explain',
        'prompt' => 'New rule for Scala: handwriting on a Meijer receipt suggests CHURCH, none suggests EG PERSONAL.'])
        ->json['task_id'];
    list(, $lease) = claimTask($w, $other);
    eq(200, $w->call('POST', "/worker/tasks/$other/complete", $w->worker,
                     ['lease_token' => $lease, 'ok' => false, 'error' => 'claude stopped with error_max_turns'])->status);
    alertsNow($w);
    $st = reqTool($w, 'request_status', ['request_id' => $req['request_id']]);
    eq('missing', $st['deliverables'][0]['status']);
    eq(null, $st['deliverables'][0]['task_id']);
    ok($st['phase'] !== 'blocked', 'the request is not blocked by work that was never its own: ' . $st['phase']);

    // the task that IS its own work still lands on it, with no match given
    $mine = $w->submit(['operation' => 'explain',
        'prompt' => 'Diagnose why the Notes attachment PDF prints blank and correct it.'])->json['task_id'];
    alertsNow($w);
    $st = reqTool($w, 'request_status', ['request_id' => $req['request_id']]);
    eq($mine, $st['deliverables'][0]['task_id']);
});

// EG, 2026-11-18: "add the explicit request_id". Until now every task a client submitted
// joined that client's newest open request, so one request had thirteen tasks hanging off
// it, most of them other work. A submitter can now name the request its task is for.
test('request: a task names its request, and the named one beats the adopted one', function () {
    $w    = alertWorld();
    $old  = reqTool($w, 'request_open', ['title' => 'Fix the Notes print workflow', 'agents' => ['codex'],
        'idempotency_key' => 'notes',
        'deliverables' => [['label' => 'Diagnose the Notes print path', 'agent' => 'codex', 'operation' => 'explain']]]);
    $new  = reqTool($w, 'request_open', ['title' => 'Explain the Scala receipt routes', 'agents' => ['codex'],
        'idempotency_key' => 'scala']);

    // with no request_id the newest open request adopts it -- the old behaviour, unchanged
    $adopted = $w->submit(['operation' => 'explain', 'prompt' => 'Diagnose the Notes print path and say what is wrong.']);
    eq($new['request_id'], $adopted->json['request_id']);
    eq('adopted', $adopted->json['request_link']);

    // naming the request puts it where it belongs, however old that request is
    $declared = $w->submit(['operation' => 'explain', 'request_id' => $old['request_id'],
        'prompt' => 'Find why the attachment did not reach the spooler.']);
    eq($old['request_id'], $declared->json['request_id']);
    eq('declared', $declared->json['request_link']);

    $st = reqTool($w, 'request_status', ['request_id' => $old['request_id']]);
    eq($declared->json['task_id'], $st['deliverables'][0]['task_id']);
    eq('declared', $st['child_tasks'][0]['link']);

    // the same words, adopted by the other request, are still only adopted there
    $other = reqTool($w, 'request_status', ['request_id' => $new['request_id']]);
    eq('adopted', $other['child_tasks'][0]['link']);

    // and when both are on one request, the named one is the deliverable's task
    $also = $w->submit(['operation' => 'explain', 'request_id' => $new['request_id'],
        'prompt' => 'Diagnose the Notes print path once more.'])->json['task_id'];
    eq($new['request_id'], $w->submit(['operation' => 'explain',
        'prompt' => 'Diagnose the Notes print path a third time.'])->json['request_id']);
    $after = reqTool($w, 'request_status', ['request_id' => $new['request_id']]);
    $links = [];
    foreach ($after['child_tasks'] as $t) {
        $links[$t['task_id']] = $t['link'];
    }
    eq('declared', $links[$also]);
});

test('request: a named request does not bypass an explicit or ambiguous deliverable match', function () {
    $w = alertWorld();
    $request = reqTool($w, 'request_open', ['title' => 'Check the printer', 'agents' => ['codex'],
        'deliverables' => [
            ['label' => 'Printer setup', 'agent' => 'codex', 'operation' => 'explain', 'match' => 'printer setup'],
            ['label' => 'Scan workflow', 'agent' => 'codex', 'operation' => 'explain'],
        ]]);
    $w->submit(['operation' => 'explain', 'request_id' => $request['request_id'], 'prompt' => 'Review the cover sheet.']);
    $st = reqTool($w, 'request_status', ['request_id' => $request['request_id']]);
    eq(['missing', 'missing'], array_column($st['deliverables'], 'status'));
});

// 2026-11-26: "fix tasks wrongly attached to older supervised requests". Adoption had no age
// limit, so a four-day-old request naming claude-sonnet had collected 191 tasks, nearly all of
// them later, unrelated work. Past the window a request is reached only by naming it.
test('request: a request older than the adoption window adopts nothing, but can still be named', function () {
    $w   = alertWorld();
    $old = reqTool($w, 'request_open', ['title' => 'Add the supervisor as a second pilot', 'agents' => ['codex'],
        'idempotency_key' => 'pilot']);
    $young = $w->submit(['operation' => 'explain', 'prompt' => 'Explain the pilot plan.']);
    eq($old['request_id'], $young->json['request_id']);
    eq('adopted', $young->json['request_link']);

    $w->clock->t += RequestPolicy::defaults()['adopt_window_seconds'] + 1;
    $late = $w->submit(['operation' => 'explain', 'prompt' => 'Explain the Scala receipt routes.']);
    eq(true, in_array($late->status, [200, 201, 202], true), 'the task is still queued: ' . $late->status);
    eq(null, $late->json['request_id'] ?? null);
    eq(null, $late->json['request_link'] ?? null);

    $named = $w->submit(['operation' => 'explain', 'request_id' => $old['request_id'], 'prompt' => 'Explain the pilot plan again.']);
    eq($old['request_id'], $named->json['request_id']);
    eq('declared', $named->json['request_link']);

    $st  = reqTool($w, 'request_status', ['request_id' => $old['request_id']]);
    $ids = array_map(function ($t) { return $t['task_id']; }, $st['child_tasks']);
    sort($ids);
    $want = [$young->json['task_id'], $named->json['task_id']];
    sort($want);
    eq($want, $ids);

    // a request opened now adopts again, as before
    $fresh = reqTool($w, 'request_open', ['title' => 'Explain the watch', 'agents' => ['codex'], 'idempotency_key' => 'watch']);
    eq($fresh['request_id'], $w->submit(['operation' => 'explain', 'prompt' => 'Explain the watch.'])->json['request_id']);
});

test('request: a request_id that cannot be used is refused, and no task is queued for it', function () {
    $w   = alertWorld();
    $req = reqTool($w, 'request_open', ['title' => 'Explain the watch', 'agents' => ['codex']]);
    $mine = reqTool($w, 'request_open', ['title' => 'Print something', 'agents' => ['printer'],
        'idempotency_key' => 'printing']);
    $before = (int) $w->pdo->query('SELECT COUNT(*) FROM tasks')->fetchColumn();

    $bad = $w->submit(['request_id' => 'not-a-request-id']);
    eq(422, $bad->status);
    ok(strpos((string) json_encode($bad->json), 'request_id must be') !== false, (string) json_encode($bad->json));

    $missing = $w->submit(['request_id' => 'rq_' . str_repeat('a', 24)]);
    eq(404, $missing->status);
    eq('no_such_request', $missing->json['error']['code']);

    // another client's request reads as absent, so ids cannot be probed across clients
    $theirs = $w->submit(['request_id' => $req['request_id']], $w->client2);
    eq(404, $theirs->status);
    eq('no_such_request', $theirs->json['error']['code']);

    // a request that does not cover this agent
    $mismatch = $w->submit(['request_id' => $mine['request_id']]);
    eq(409, $mismatch->status);
    eq('request_agent_mismatch', $mismatch->json['error']['code']);

    reqTool($w, 'request_close', ['request_id' => $req['request_id'], 'outcome' => 'cancelled', 'reason' => 'EG dropped it']);
    $closed = $w->submit(['request_id' => $req['request_id']]);
    eq(409, $closed->status);
    eq('request_closed', $closed->json['error']['code']);

    eq($before, (int) $w->pdo->query('SELECT COUNT(*) FROM tasks')->fetchColumn());
});

// 2026-11-27, rq_0fc36ccf500810416e5ac792: the request closed as completed when its todo was QUEUED in a
// supervisor's inbox, minutes before the todo ran. A handed-over deliverable is met only by a read that finds
// the work in completed, failed by one that finds it in failed, and otherwise waits with the read to submit.
test('request: a todo that was only queued is not completion; a read that finds it completed is', function () {
    $id   = '20261127T151142Z_7f3a9c01_from_supervisor-sqmc';
    $read = ['supervisor' => 'read', 'machine' => 'SQMC', 'id' => $id];
    $handoff = ['agent' => 'codex', 'operation' => 'explain', 'prompt' => $read, 'what' => "todo $id on SQMC"];
    $finish = function (World $w, string $task, bool $ok, array $details) {
        list(, $lease) = claimTask($w, $task);
        eq(200, $w->call('POST', "/worker/tasks/$task/complete", $w->worker,
                         ['lease_token' => $lease, 'ok' => $ok, 'summary' => 'done', 'body' => '', 'details' => $details])->status);
    };
    $seen = function (string $box) use ($id) {
        return ['supervisor' => 'read', 'ok' => true, 'verified' => true,
                'handoff_state' => ['id' => $id, 'box' => $box, 'machine' => 'SQMC',
                                    'result' => $box === 'completed' ? 'report written' : '',
                                    'error' => $box === 'failed' ? 'the guard refused the edit' : '']];
    };
    foreach (['completed', 'failed'] as $end) {
        $w   = alertWorld();
        $req = reqTool($w, 'request_open', ['title' => 'Write the supervisor report', 'agents' => ['codex'],
            'deliverables' => [['label' => 'Report written', 'agent' => 'codex', 'operation' => 'explain',
                                'match' => 'report']]]);
        $todo = $w->submit(['operation' => 'explain', 'request_id' => $req['request_id'],
            'prompt' => '{"supervisor":"todo","machine":"SQMC","text":"write the report"}'])->json['task_id'];
        $finish($w, $todo, true, ['supervisor' => 'todo', 'handoff' => $handoff]);
        $st = reqTool($w, 'request_status', ['request_id' => $req['request_id']]);
        ok($st['phase'] !== 'completed', 'queued is not done: ' . $st['phase']);
        $d = $st['deliverables'][0];
        eq('submitted', $d['status']);
        ok(strpos($d['why'], json_encode($read, JSON_UNESCAPED_SLASHES)) !== false && strpos($d['why'], 'never the todo again') !== false,
           $d['why']);

        // a read that still finds it working changes nothing
        $r1 = $w->submit(['operation' => 'explain', 'prompt' => json_encode($read)])->json['task_id'];
        $finish($w, $r1, true, $seen('in_process'));
        $st = reqTool($w, 'request_status', ['request_id' => $req['request_id']]);
        eq('submitted', $st['deliverables'][0]['status']);
        ok(strpos($st['deliverables'][0]['why'], 'last seen in in_process') !== false, $st['deliverables'][0]['why']);

        $w->clock->t += 5;
        $elsewhere = $w->submit(['operation' => 'explain', 'prompt' => 'wrong machine'])->json['task_id'];
        $wrong = $seen('completed');
        $wrong['handoff_state']['machine'] = 'R46';
        $finish($w, $elsewhere, true, $wrong);
        $other = reqTool($w, 'request_open', ['title' => 'Another request']);
        $foreign = $w->submit(['operation' => 'explain', 'prompt' => json_encode($read),
                              'request_id' => $other['request_id']])->json['task_id'];
        $finish($w, $foreign, true, $seen('completed'));
        $st = reqTool($w, 'request_status', ['request_id' => $req['request_id']]);
        eq('submitted', $st['deliverables'][0]['status']);
        ok(strpos($st['deliverables'][0]['why'], $r1) !== false, 'unrelated reads cannot replace the correlated read');
        $w->clock->t += 5;
        $r2 = $w->submit(['operation' => 'explain', 'prompt' => json_encode($read), 'idempotency_key' => 'second-read'])
            ->json['task_id'];
        $finish($w, $r2, true, $seen($end));
        $st = reqTool($w, 'request_status', ['request_id' => $req['request_id']]);
        if ($end === 'completed') {
            eq('completed', $st['phase']);
            ok(strpos($st['deliverables'][0]['evidence'], "found in completed by task $r2") !== false
               && strpos($st['deliverables'][0]['evidence'], 'report written') !== false, $st['deliverables'][0]['evidence']);
        } else {
            eq('blocked', $st['phase']);
            eq('failed', $st['deliverables'][0]['status']);
            ok(strpos($st['deliverables'][0]['why'], 'the guard refused the edit') !== false, $st['deliverables'][0]['why']);
        }
    }

    // 2026-11-28, rq_9687210f337e8999aa7de22d: the read of one deliverable's todo is not another deliverable's work
    $w   = alertWorld();
    $req = reqTool($w, 'request_open', ['title' => 'Enroll the computer', 'agents' => ['codex'], 'deliverables' => [
        ['label' => 'Report written', 'agent' => 'codex', 'operation' => 'explain', 'match' => 'write the report'],
        ['label' => 'Supervisor verified live', 'agent' => 'codex', 'operation' => 'explain']]]);
    $todo = $w->submit(['operation' => 'explain', 'request_id' => $req['request_id'],
        'prompt' => '{"supervisor":"todo","machine":"SQMC","text":"write the report"}'])->json['task_id'];
    $finish($w, $todo, true, ['supervisor' => 'todo', 'handoff' => $handoff]);
    $w->clock->t += 5;
    $r = $w->submit(['operation' => 'explain', 'request_id' => $req['request_id'], 'prompt' => json_encode($read)])->json['task_id'];
    $finish($w, $r, true, $seen('completed'));
    $st = reqTool($w, 'request_status', ['request_id' => $req['request_id']]);
    eq('met', $st['deliverables'][0]['status']);
    ok($st['deliverables'][1]['status'] !== 'met', 'one read proved two deliverables: ' . $st['deliverables'][1]['evidence']);
    eq('open', $st['state']);

    // a task whose details name no handoff is met on success, as before
    $w   = alertWorld();
    $req = reqTool($w, 'request_open', ['title' => 'Explain the scanner', 'agents' => ['codex'],
        'deliverables' => [['label' => 'Explanation', 'agent' => 'codex', 'operation' => 'explain']]]);
    $t = $w->submit(['operation' => 'explain', 'request_id' => $req['request_id'], 'prompt' => 'Explain the scanner.'])
        ->json['task_id'];
    $finish($w, $t, true, ['supervisor' => 'status']);
    eq('completed', reqTool($w, 'request_status', ['request_id' => $req['request_id']])['phase']);

    // and while it waits, the stalled alert says to read it, not to resend it
    $w   = alertWorld();
    $req = reqTool($w, 'request_open', ['title' => 'Write the supervisor report', 'agents' => ['codex'],
        'deliverables' => [['label' => 'Report written', 'agent' => 'codex', 'operation' => 'explain', 'match' => 'report']]]);
    $todo = $w->submit(['operation' => 'explain', 'request_id' => $req['request_id'],
        'prompt' => '{"supervisor":"todo","machine":"SQMC","text":"write the report"}'])->json['task_id'];
    $finish($w, $todo, true, ['supervisor' => 'todo', 'handoff' => $handoff]);
    $w->clock->t += 301;
    $a = requestAlert($w, 'request_stalled', $req['request_id']);
    ok($a !== null, 'a queued todo that is never read back is a stalled request');
    ok(strpos($a['recommended_action'], 'Read it once now') !== false
       && strpos($a['recommended_action'], 'Never resend the todo') !== false, $a['recommended_action'] ?? '');
});

// 2026-11-27, rq_9687210f337e8999aa7de22d: ChatGPT sent the machine supervisor
// {"supervisor":"todo","machine":"SQMC","todo":"..."} -- the text under "todo", not "text". The
// worker refused it in 9 s and the watch blocked the request in 2 s, but the alert said only
// "Tell EG exactly what is needed", so a request any requester could correct waited on a person.
test('request: a refused deliverable says what to correct and to resend it once, not to fetch EG', function () {
    $w   = alertWorld();
    $req = reqTool($w, 'request_open', ['title' => 'Supervised enrollment of Dad\'s computer', 'agents' => ['codex'],
        'idempotency_key' => 'dad-enroll',
        'deliverables' => [['label' => 'Supervisor acknowledges and starts', 'agent' => 'codex', 'operation' => 'explain',
                            'match' => 'enroll']]]);
    $task = $w->submit(['operation' => 'explain', 'request_id' => $req['request_id'],
        'prompt' => '{"supervisor":"todo","machine":"SQMC","todo":"enroll Dad"}'])->json['task_id'];
    list(, $lease) = claimTask($w, $task);
    $why = 'refused by the worker: todo does not take: todo; it takes machine, text, e.g. '
         . '{"supervisor": "todo", "machine": "SQMC", "text": "<what to do>"}';
    // the worker reports a refusal as a non-retryable fail (agent_bridge_worker/service.py), not a complete
    eq(200, $w->call('POST', "/worker/tasks/$task/fail", $w->worker,
                     ['lease_token' => $lease, 'reason' => $why, 'retryable' => false])->status);
    $a = requestAlert($w, 'request_blocked', $req['request_id']);
    ok($a !== null, 'the refusal blocks the request');
    $act = $a['recommended_action'];
    ok(strpos($act, 'refused by the codex worker before anything ran') !== false, $act);
    ok(strpos($act, '"text": "<what to do>"') !== false, 'the worker\'s own correction is carried: ' . $act);
    ok(strpos($act, 'submit it once') !== false && strpos($act, 'new idempotency_key') !== false
       && strpos($act, $req['request_id']) !== false, $act);
    ok(strpos($act, 'Never resend it unchanged') !== false && strpos($act, 'Tell EG exactly') === false, $act);
    $st = reqTool($w, 'request_status', ['request_id' => $req['request_id']]);
    eq('blocked', $st['phase']);

    // an ordinary failure (something ran and went wrong) still goes to EG, unchanged
    $w2   = alertWorld();
    $req2 = reqTool($w2, 'request_open', ['title' => 'Diagnose the scanner', 'agents' => ['codex'],
        'deliverables' => [['label' => 'Diagnosis', 'agent' => 'codex', 'operation' => 'explain']]]);
    $t2 = $w2->submit(['operation' => 'explain', 'request_id' => $req2['request_id'], 'prompt' => 'Diagnose the scanner.'])
        ->json['task_id'];
    list(, $l2) = claimTask($w2, $t2);
    eq(200, $w2->call('POST', "/worker/tasks/$t2/complete", $w2->worker,
                      ['lease_token' => $l2, 'ok' => false, 'error' => 'claude stopped with error_max_turns'])->status);
    $a2 = requestAlert($w2, 'request_blocked', $req2['request_id']);
    ok($a2 !== null && strpos($a2['recommended_action'], 'Tell EG exactly') !== false, $a2['recommended_action'] ?? '');
});

test('request 2026-11-28: work that finished with nothing following is idle, never running, and names the next action', function () {
    $policy = new RequestPolicy();
    $req    = ['id' => 'rq_x', 'title' => 't', 'client_label' => 'oauth: ChatGPT', 'state' => 'open', 'phase' => 'running',
               'blocked_on' => null, 'blocked_owner' => null, 'progress_note' => 'a repair was claimed', 'deliverables' => '[]',
               'last_progress_at' => 1000];
    $done   = ['id' => 't_1', 'agent' => 'codex-writer', 'operation' => 'implement', 'state' => 'succeeded', 'attempts' => 1,
               'max_attempts' => 3, 'prompt' => 'x', 'created_at' => 1000, 'last_event_at' => 1000];
    $a = $policy->assess($req, [$done], null, 1400);
    eq('idle', $a['phase']);
    ok(strpos($a['next_action'], 'Nothing is executing') === 0, $a['next_action']);
    ok(strpos($a['next_action'], 'can never close by itself') !== false, 'says why it will not finish alone');
    $alert = $a['candidates']['request_stalled:rq_x'];
    eq($a['next_action'], $alert['recommended_action'], 'the alert and the view say the same next step');
    ok(strpos($alert['problem'], 'stage: idle') !== false, $alert['problem']);
    eq('running', $policy->assess($req, [['state' => 'running'] + $done], null, 1010)['phase']);
});


/** A world with a request supervisor token: [world, token]. */
function supervisedWorld(): array
{
    $w = alertWorld();
    $issued = \AgentBridge\TokenAuthenticator::issue($w->pdo, $w->ids, $w->clock, 'client', 'request supervisor');
    $w->rebuild(['request_supervisors' => [$issued['id']]]);
    return [$w, $issued['token']];
}

function supervise(World $w, string $token, string $id, array $body)
{
    return $w->call('POST', "/requests/$id/supervise", $token, $body);
}

test('request supervisor: a claim silences the stall alert, counts as a recovery, and its report names what is needed and from whom', function () {
    list($w, $sup) = supervisedWorld();
    $id = reqTool($w, 'request_open', ['title' => 'Build the follow-through', 'agents' => ['codex']])['request_id'];
    eq(409, supervise($w, $sup, $id, ['action' => 'claim'])->status, 'not while its owner just moved it');
    $w->clock->t += 200;
    alertsNow($w);
    ok(requestAlert($w, 'request_stalled', $id) !== null, 'stalled before the claim');
    $r = supervise($w, $sup, $id, ['action' => 'claim', 'lease_seconds' => 600]);
    eq(200, $r->status);
    eq('recovering', $r->json['phase']);
    eq('request supervisor', $r->json['responsible']);
    eq(1, $r->json['recovery_attempts']);
    eq(409, supervise($w, $sup, $id, ['action' => 'claim'])->status, 'claimed once');
    $w->clock->t += 300;
    alertsNow($w);
    eq(null, requestAlert($w, 'request_stalled', $id), 'being worked is not stalled');
    eq(422, supervise($w, $sup, $id, ['action' => 'report', 'finding' => 'looked'])->status, 'no report without a blocker and owner');
    $done = supervise($w, $sup, $id, ['action' => 'report', 'finding' => 'Code is on branch supervisor/x, tests pass.',
                                      'blocked_on' => 'Review and deploy the branch', 'blocked_owner' => 'EG']);
    eq(200, $done->status);
    eq('blocked', $done->json['phase']);
    eq('EG', $done->json['responsible']);
    eq('open', $done->json['state'], 'a supervisor never closes');
    ok(strpos($done->json['progress_note'], 'Supervisor: Code is on branch') === 0, 'the finding is recorded');
    eq(0, printTasks($w));
});

test('request supervisor: a lapsed or released claim brings the stall alert back', function () {
    list($w, $sup) = supervisedWorld();
    $id = reqTool($w, 'request_open', ['title' => 'Look into it', 'agents' => ['codex']])['request_id'];
    $w->clock->t += 200;
    eq(200, supervise($w, $sup, $id, ['action' => 'claim', 'lease_seconds' => 60])->status);
    $w->clock->t += 61;
    alertsNow($w);
    ok(requestAlert($w, 'request_stalled', $id) !== null, 'a claim that lapses hides nothing');
    eq(409, supervise($w, $sup, $id, ['action' => 'report', 'finding' => 'late result',
        'blocked_on' => 'stale prerequisite', 'blocked_owner' => 'EG'])->status);
    eq(409, supervise($w, $sup, $id, ['action' => 'release'])->status);
    eq(200, supervise($w, $sup, $id, ['action' => 'claim'])->status, 'and may be taken up again');
    $r = supervise($w, $sup, $id, ['action' => 'release', 'reason' => 'usage limit']);
    eq(200, $r->status);
    eq('queued', $r->json['phase']);
    ok(in_array('recovery_failed', requestEvents($w, $id), true), 'the failure is recorded');
});

test('request supervisor: only its own token, only claim/report/release, and the owner takes a request back', function () {
    list($w, $sup) = supervisedWorld();
    $id = reqTool($w, 'request_open', ['title' => 'Mine', 'agents' => ['codex']])['request_id'];
    $w->clock->t += 200;
    eq(403, supervise($w, $w->client, $id, ['action' => 'claim'])->status, 'an ordinary client is not a supervisor');
    eq(403, $w->call('POST', "/requests/$id/close", $sup, ['outcome' => 'cancelled', 'reason' => 'no'])->status);
    eq(422, supervise($w, $sup, $id, ['action' => 'close'])->status);
    eq(200, supervise($w, $sup, $id, ['action' => 'claim'])->status);
    reqTool($w, 'request_update', ['request_id' => $id, 'progress' => 'I am on it']);
    $late = supervise($w, $sup, $id, ['action' => 'report', 'finding' => 'f', 'blocked_on' => 'b', 'blocked_owner' => 'EG']);
    eq(409, $late->status, 'the owner acted: the claim is gone');
    eq('idle', reqTool($w, 'request_status', ['request_id' => $id])['phase']);
});

// 2026-11-28, EG: every report ended "blocked on EG", and a spoken alert and a mail followed three minutes later.
test('request supervisor: a filed report waits quietly; the owner or new work makes it alert again', function () {
    list($w, $sup) = supervisedWorld();
    $id = reqTool($w, 'request_open', ['title' => 'Quiet report', 'agents' => ['codex']])['request_id'];
    $w->clock->t += 200;
    eq(200, supervise($w, $sup, $id, ['action' => 'claim'])->status);
    eq(200, supervise($w, $sup, $id, ['action' => 'report', 'finding' => 'f', 'blocked_on' => 'EG must review', 'blocked_owner' => 'EG'])->status);
    $escalations = function () use ($w, $id) { return count(array_keys(requestEvents($w, $id), 'escalated', true)); };
    $before = $escalations();              // it had already escalated while idle, before the claim
    $w->clock->t += 3600;
    alertsNow($w);
    eq(null, requestAlert($w, 'request_blocked', $id), 'a report is not an alarm');
    $view = reqTool($w, 'request_status', ['request_id' => $id]);
    eq('blocked', $view['phase']);
    eq('waiting', $view['timer'], 'so no escalation mail either');
    eq('EG must review', $view['blocked_on'], 'still listed with what it needs');
    eq($before, $escalations(), 'nothing new escalates');
    reqTool($w, 'request_update', ['request_id' => $id, 'blocked_on' => 'the printer is off']);
    $w->clock->t += 3600;
    alertsNow($w);
    ok(requestAlert($w, 'request_blocked', $id) !== null, "the owner's own blocker alerts as before");
});

// One request held 191 child tasks on 2026-12-04, and every list carried all of them twice over MCP.
test('request: a list row keeps unfinished work and the newest finished tasks; request_status keeps everything', function () {
    $w  = alertWorld();
    $id = reqTool($w, 'request_open', ['title' => 'A long request', 'agents' => ['codex'], 'idempotency_key' => 'long'])['request_id'];
    $ids = [];
    for ($i = 0; $i < 12; $i++) {
        $w->clock->t += 1;
        $ids[] = $w->submit(['operation' => 'explain', 'prompt' => 'Explain part ' . $i, 'request_id' => $id,
                             'idempotency_key' => 'part-' . $i])->json['task_id'];
    }
    $finish = $w->pdo->prepare("UPDATE tasks SET state = 'succeeded' WHERE id = ?");
    foreach (array_slice($ids, 1) as $done) {              // the oldest is still queued
        $finish->execute([$done]);
    }
    $full = reqTool($w, 'request_status', ['request_id' => $id]);
    eq($ids, array_column($full['child_tasks'], 'task_id'));
    eq(0, $full['child_tasks_omitted']);
    $alerts = reqTool($w, 'bridge_alerts')['requests'];
    eq([1, 'request_list'], [$alerts['open'], $alerts['see']]);
    foreach ([reqTool($w, 'request_list')['requests'][0], alertsNow($w)['requests']['open'][0]] as $row) {
        eq(array_merge([$ids[0]], array_slice($ids, -8)), array_column($row['child_tasks'], 'task_id'));
        eq([12, 3], [$row['child_task_count'], $row['child_tasks_omitted']]);
    }
});

test('request: a listing is read page by page, every request once, and a foreign cursor reads as absent', function () {
    $w   = alertWorld();
    $all = [];
    for ($i = 0; $i < 7; $i++) {                           // the same second: the id breaks the tie
        $all[] = reqTool($w, 'request_open', ['title' => 'Request ' . $i, 'idempotency_key' => 'page-' . $i])['request_id'];
    }
    $seen = [];
    $cursor = '';
    $pages = 0;
    do {
        $page   = reqTool($w, 'request_list', ['limit' => 3] + ($cursor === '' ? [] : ['cursor' => $cursor]));
        $seen   = array_merge($seen, array_column($page['requests'], 'request_id'));
        $cursor = (string) $page['next_cursor'];
        $pages++;
    } while ($cursor !== '' && $pages < 10);
    sort($all);
    $sorted = $seen;
    sort($sorted);
    eq([3, $all], [$pages, $sorted]);
    eq(3, count($w->call('GET', '/requests', $w->client, null, ['limit' => '3'])->json['requests']));
    eq(true, tool($w, 'request_list', ['limit' => 51])['isError']);
    eq(true, tool($w, 'request_list', ['cursor' => 'rq_' . str_repeat('0', 24)])['isError']);
});

// 2026-12-10, supervisor reliability repair. Defect A: a Machine Supervisor status or mailbox read was counted as
// progress, so a request whose only activity was reading kept looking alive. Defect H: a request whose worker was busy
// on a long task, heartbeating its lease, warned and escalated by age alone; and one whose todo was waiting in
// another machine's inbox read as stalled on its requester.
function relyRequest(array $deliverables = []): array
{
    return ['id' => 'rq_rely', 'title' => 'Reliability', 'client_label' => 'EG', 'state' => 'open', 'blocked_on' => null,
            'blocked_owner' => null, 'progress_note' => null, 'created_at' => 0, 'last_progress_at' => 0,
            'deliverables' => json_encode($deliverables)];
}

function relyTask(string $id, array $fields): array
{
    return $fields + ['id' => $id, 'agent' => 'machine-supervisor', 'operation' => 'inspect', 'state' => 'succeeded',
                      'attempts' => 1, 'max_attempts' => 2, 'prompt' => '', 'created_at' => 0, 'last_event_at' => null,
                      'last_error' => null, 'result_summary' => '', 'result_details' => null];
}

test('request reliability A: Machine Supervisor status, mailbox, machines and read tasks are checks, not progress', function () {
    $p = new RequestPolicy();
    foreach (['status', 'mailbox', 'machines', 'read'] as $op) {
        $read = relyTask('t_' . $op, ['prompt' => '{"supervisor": "' . $op . '", "machine": "SQMC"}',
                                      'created_at' => 900, 'last_event_at' => 900]);
        ok($p->isCheckTask($read), $op . ' is a check');
        $a = $p->assess(relyRequest(), [$read], null, 1000);
        eq(0, $a['progress_at'], $op . ' moved progress');
        eq('escalated', $a['timer'], $op);
        ok(isset($a['candidates']['request_stalled:rq_rely']), $op . ' must not hide the stall');
    }
    $todo = relyTask('t_todo', ['prompt' => '{"supervisor":"todo","machine":"SQMC","text":"x"}', 'created_at' => 900]);
    ok(!$p->isCheckTask($todo), 'a todo is work');
    eq(900, $p->assess(relyRequest(), [$todo], null, 1000)['progress_at'], 'a todo is progress');
    ok(!$p->isCheckTask(relyTask('t_c', ['agent' => 'codex', 'prompt' => '{"supervisor":"status"}'])),
       'the rule names the machine-supervisor agent only');
    // A request that asked for exactly that read still counts it as its work.
    $wanted = relyRequest([['key' => 's', 'label' => 'SQMC status', 'agent' => 'machine-supervisor', 'operation' => 'inspect',
                            'match' => 'SQMC']]);
    $running = relyTask('t_s', ['prompt' => '{"supervisor":"status","machine":"SQMC"}', 'state' => 'running',
                                'created_at' => 990, 'last_event_at' => 995]);
    $a = $p->assess($wanted, [$running], null, 1000);
    eq('running', $a['phase']);
    eq(995, $a['progress_at']);
});

test('request reliability H: a live lease is busy, not stalled; a lapsed lease or the busy cap escalates again', function () {
    $p    = new RequestPolicy(['busy_max_seconds' => 3600]);
    $long = relyTask('t_long', ['agent' => 'codex', 'operation' => 'implement', 'prompt' => 'build it', 'state' => 'running',
                                'created_at' => 0, 'last_event_at' => 0, 'lease_expires_at' => 1060]);
    $a = $p->assess(relyRequest(), [$long], null, 1000);
    eq('busy', $a['timer']);
    eq([], $a['candidates']);
    eq([], array_values(array_filter($a['events'], function ($e) {
        return in_array($e[0], ['no_progress', 'warning', 'timed_out', 'escalated'], true);
    })), 'no escalation event while busy');
    eq(3600, $a['deadline_at']);
    eq('escalated', $p->assess(relyRequest(), [$long], null, 1061)['timer'], 'a lapsed lease is a stall again');
    $kept = ['lease_expires_at' => 3700] + $long;
    eq('escalated', $p->assess(relyRequest(), [$kept], null, 3600)['timer'], 'busy is capped');
    // the gateway's own clock decides: a worker whose clock runs ahead cannot keep a lease alive
    $queued = ['state' => 'queued', 'lease_expires_at' => null] + $long;
    eq('escalated', $p->assess(relyRequest(), [$queued], null, 1000)['timer'], 'queued with no lease is not busy');
});

test('request reliability H: handed-over work last seen in new or in_process waits on that agent, up to its cap', function () {
    $id   = '20261210T120000Z_0a1b2c3d_from_supervisor-bati';
    $read = ['supervisor' => 'read', 'machine' => 'BATI', 'id' => $id];
    $todo = relyTask('t_todo', ['prompt' => '{"supervisor":"todo","machine":"BATI","text":"repair"}', 'created_at' => 0,
                                'result_details' => json_encode(['handoff' => ['agent' => 'machine-supervisor',
                                    'operation' => 'inspect', 'prompt' => $read, 'what' => "todo $id on BATI"]])]);
    $req  = relyRequest([['key' => 'r', 'label' => 'Repair', 'agent' => 'machine-supervisor', 'operation' => 'inspect',
                          'match' => 'repair']]);
    $p    = new RequestPolicy(['waiting_agent_max_seconds' => 7200]);
    foreach (['new', 'in_process'] as $box) {
        $seen = ['handoff_details' => json_encode(['handoff_state' => ['id' => $id, 'box' => $box]]),
                 'handoff_task' => 't_read'] + $todo;
        $a = $p->assess($req, [$seen], null, 1000);
        eq('idle', $a['phase']);
        eq('waiting_agent', $a['timer'], $box);
        eq([], $a['candidates'], $box);
        ok(strpos($a['responsible'], 'machine-supervisor') !== false && strpos($a['responsible'], $box) !== false, $a['responsible']);
        eq('escalated', $p->assess($req, [$seen], null, 7200)['timer'], 'waiting is capped');
    }
    eq('escalated', $p->assess($req, [$todo], null, 1000)['timer'], 'never read back: not known to be waiting');
});

test('request reliability H: the store reports a running task\'s lease on the gateway clock, and the request reads busy', function () {
    $w   = alertWorld();
    $req = reqTool($w, 'request_open', ['title' => 'Reconcile the statement', 'agents' => ['codex']]);
    $id  = $req['request_id'];
    list($task, $lease) = $w->running();
    $rows = (new \AgentBridge\SqliteRequestStore($w->pdo))->tasks($id);
    eq($task, $rows[0]['id']);
    ok((int) $rows[0]['lease_expires_at'] > $w->clock->t, 'the lease is read with the task');
    for ($i = 0; $i < 5; $i++) {                         // ten minutes of work, heartbeating inside each lease
        $w->clock->t += 50;
        eq(200, $w->call('POST', "/worker/tasks/$task/heartbeat", $w->worker, ['lease_token' => $lease])->status);
    }
    alertsNow($w);
    $st = reqTool($w, 'request_status', ['request_id' => $id]);
    eq('busy', $st['timer']);
    eq(null, requestAlert($w, 'request_stalled', $id), 'busy is not a stall');
});


test('request: a machine-supervisor report with outstanding work cannot complete a deliverable', function () {
    $id = '20261212T023753Z_31ef3ad3_from_chatgpt-bridge';
    $req = relyRequest([['key' => 'd1', 'label' => 'Live release check', 'agent' => 'machine-supervisor',
                        'operation' => 'implement', 'match' => 'release']]);
    $handoff = ['agent' => 'machine-supervisor', 'operation' => 'inspect',
                'prompt' => ['supervisor' => 'read', 'machine' => 'SQMC', 'id' => $id]];
    $todo = relyTask('t_todo', ['operation' => 'implement', 'prompt' => 'Check the release',
        'result_details' => json_encode(['handoff' => $handoff]), 'handoff_task' => 't_read']);
    $answer = ['reached' => true, 'error' => '', 'needs' => '', 'actions' => [], 'diagnosis' => 'Read exact revision'];
    $case = function (array $state, string $expected, array $task = [], array $criterion = []) use ($id, $req, $todo) {
        $deliverables = json_decode($req['deliverables'], true);
        $deliverables[0] = $criterion + $deliverables[0];
        $req['deliverables'] = json_encode($deliverables);
        $details = ['handoff_state' => $state + ['id' => $id, 'box' => 'completed', 'machine' => 'SQMC']];
        $out = (new RequestPolicy())->assess($req, [
            ['handoff_details' => json_encode($details)] + $task + $todo,
        ], null, 30);
        eq($expected, $out['deliverables'][0]['status']);
        eq($expected === 'met', $out['complete']);
    };
    $legacy = array_replace($todo, ['result_details' => '{}']);
    $policy = new RequestPolicy();
    eq('unconfirmed', $policy->assess($req, [$legacy], null, 30)['deliverables'][0]['status']);
    ok(!$policy->completedTask($legacy), 'legacy acknowledgement is not enough for manual close');
    ok(!$policy->completedTask($todo), 'queued handoff is not enough for manual close');
    $refusal = ['needs' => 'Release engineer must run the tests'] + $answer;
    $case(['report' => $refusal], 'unconfirmed');
    $case(['result' => json_encode($refusal)], 'unconfirmed');
    $case(['result' => '{"reached":true,'], 'unconfirmed');
    $case(['report' => ['actions' => ['deployed']] + $answer], 'unconfirmed');
    $case(['report' => $answer], 'met');
    $changed = ['report' => ['actions' => ['restarted']] + $answer];
    $criterion = ['acceptance_check' => 'worker', 'acceptance_machine' => 'SQMC'];
    $verifiedTodo = ['result_details' => json_encode(['handoff' => ['acceptance_check' => 'worker'] + $handoff]),
                     'prompt' => json_encode(['supervisor' => 'todo', 'machine' => 'SQMC',
                                              'acceptance_check' => 'worker', 'text' => 'Restart the release worker'])];
    $case($changed + ['acceptance' => ['check' => 'other', 'ok' => true]], 'unconfirmed', $verifiedTodo, $criterion);
    $case($changed + ['acceptance' => ['check' => 'worker', 'ok' => false]], 'unconfirmed', $verifiedTodo, $criterion);
    $case($changed + ['acceptance' => ['check' => 'worker', 'ok' => true]], 'unconfirmed', $verifiedTodo);
    $pass = $changed + ['acceptance' => ['check' => 'worker', 'ok' => true]];
    $case($pass, 'unconfirmed', $verifiedTodo, $criterion);
    $case($pass + ['bridge_task' => 't_another_todo'], 'unconfirmed', $verifiedTodo, $criterion);
    $case($pass + ['bridge_task' => 't_todo'], 'met', $verifiedTodo, $criterion);
});


test('request: only human-owned blockers interrupt, with a short line and full details on the board', function () {
    $w = alertWorld();
    $waiting = reqTool($w, 'request_open', ['title' => 'Supervisor repair', 'blocked_owner' => 'codex',
                         'blocked_on' => 'Focused regression execution required']);
    $human = reqTool($w, 'request_open', ['title' => 'Dad console', 'blocked_owner' => 'EG',
                       'blocked_on' => 'Confirm the local login. ' . str_repeat('Diagnostic detail ', 12)]);
    $waitAlert = requestAlert($w, 'request_blocked', $waiting['request_id']);
    $humanAlert = requestAlert($w, 'request_blocked', $human['request_id']);
    ok(strpos($waitAlert['problem'], 'Focused regression execution required') !== false, 'agent blocker still on board');
    ok(strlen($humanAlert['details']['spoken']) < 160, 'spoken summary is short');
    ok(strlen($humanAlert['problem']) > strlen($humanAlert['details']['spoken']), 'full problem retained');
    $text = implode("\n", array_column(tool($w, 'printer_list')['content'], 'text'));
    ok(strpos($text, $humanAlert['alert_id']) !== false, 'human gets an interruption');
    ok(strpos($text, $waitAlert['alert_id']) === false, 'agent blocker stays on the board');
    $next = implode("\n", array_column(tool($w, 'printer_list')['content'], 'text'));
    ok(strpos($next, $humanAlert['alert_id']) === false, 'the same blocker interrupts once');
    ok(requestAlert($w, 'request_blocked', $human['request_id']) !== null, 'the board keeps the blocker');
});


test('request: only machine-supervisor implement supports declared machine acceptance', function () {
    $w = alertWorld();
    $deliverable = ['label' => 'Restart the worker', 'agent' => 'machine-supervisor', 'operation' => 'implement',
                    'acceptance_check' => 'worker-check', 'acceptance_machine' => 'SQMC'];
    foreach ([['agent' => 'codex'], ['operation' => 'inspect'], ['acceptance_machine' => ''],
              ['acceptance_check' => 'another check']] as $invalid) {
        $reply = $w->call('POST', '/requests', $w->client, ['title' => 'Invalid acceptance',
                          'deliverables' => [$invalid + $deliverable]]);
        eq(422, $reply->status);
    }
    $reply = $w->call('POST', '/requests', $w->client, ['title' => 'Verify worker', 'deliverables' => [$deliverable]]);
    eq(201, $reply->status);
});


test('request: idempotent replay returns its persisted request ID without adopting a different request', function () {
    $w = alertWorld();
    $first = reqTool($w, 'request_open', ['title' => 'Original request']);
    $submitted = $w->submit(['request_id' => $first['request_id'], 'idempotency_key' => 'replay-original']);
    eq(201, $submitted->status);
    $second = reqTool($w, 'request_open', ['title' => 'A newer request']);
    $replayed = $w->submit(['request_id' => $second['request_id'], 'idempotency_key' => 'replay-original']);
    eq(200, $replayed->status);
    eq($submitted->json['task_id'], $replayed->json['task_id']);
    eq($first['request_id'], $replayed->json['request_id']);
    eq('declared', $replayed->json['request_link']);
    eq(0, reqTool($w, 'request_status', ['request_id' => $second['request_id']])['child_task_count']);
});
