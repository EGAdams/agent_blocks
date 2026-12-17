<?php
declare(strict_types=1);
namespace AgentBridge\Tests;

use AgentBridge\Principal;
use AgentBridge\SqliteRequestStore;
use AgentBridge\AlertViewers;

function isolationWorld(bool $browser = false): World
{
    $agents = [];
    $dadAgents = ['dad-computer', 'dad-codex', 'dad-notes'];
    if ($browser) {
        $dadAgents[] = 'lady-cash';
        $agents[] = ['name' => 'lady-cash', 'display_name' => 'Lady Cash', 'description' => 'synthetic',
                     'operations' => ['implement'], 'workspaces' => ['lady-cash'], 'write_workspaces' => ['lady-cash']];
    }
    $operations = ['inspect', 'explain', 'search_memory', 'implement', 'scan', 'print', 'print_cancel', 'print_status', 'print_discover'];
    foreach (['codex' => 'agent_blocks', 'dad-computer' => 'dad-computer', 'dad-codex' => 'dad-codex',
              'browser' => 'browser', 'chatgpt-relay' => 'chatgpt-relay', 'notes' => 'notes',
              'android-photos' => 'android-photos', 'bati-desktop' => 'bati-desktop',
              'printer' => 'printers', 'scanner' => 'scanners'] as $name => $workspace) {
        $agents[] = ['name' => $name, 'display_name' => $name, 'description' => 'synthetic',
                     'operations' => $operations, 'workspaces' => [$workspace], 'write_workspaces' => [$workspace]];
    }
    // As configured: Dad's own notes are a read-only card, list and read only, never a write workspace.
    $agents[] = ['name' => 'dad-notes', 'display_name' => 'dad-notes', 'description' => 'synthetic',
                 'operations' => ['inspect'], 'workspaces' => ['dad-notes']];
    $w = new World(['agents' => $agents, 'allowed_operations' => $operations,
        'allowed_modes' => ['read_only', 'workspace_write', 'device_control'],
        'alert_viewers' => ['test client'],
        // Deliberately broad device scopes test the task-scope backstop, including cached data.
        'printer_scopes' => ['*' => \AgentBridge\PrinterScopes::ALL],
        'scanner_scopes' => ['*' => \AgentBridge\ScannerScopes::ALL],
        'browser_wait_seconds' => 0, 'relay_wait_seconds' => 0, 'notes_wait_seconds' => 0,
        'android_wait_seconds' => 0, 'bati_wait_seconds' => 0]);
    $id = $w->pdo->query("SELECT id FROM api_tokens WHERE label = 'other client'")->fetchColumn();
    $worker = $w->pdo->query("SELECT id FROM api_tokens WHERE role = 'worker'")->fetchColumn();
    $owner = $w->pdo->query("SELECT id FROM api_tokens WHERE label = 'test client'")->fetchColumn();
    $w->rebuild(['client_scopes' => [$owner => ['sender' => 'chatgpt-bridge'], $id => ['sender' => 'chatgpt-bridge',
        'agents' => $dadAgents, 'workspaces' => $dadAgents,
        'operations' => ['inspect', 'implement']]], 'worker_pins' => [$worker => $dadAgents],
        'protected_agents' => array_merge(['notes'], $dadAgents),
        'alert_viewers' => [$owner]]);   // as live: owners named by id
    return $w;
}

function dadEnvelope(string $agent = 'dad-computer'): array
{
    return ['agent' => $agent, 'workspace' => $agent, 'operation' => $agent === 'dad-codex' ? 'implement' : 'inspect',
            'approval_mode' => $agent === 'dad-codex' ? 'workspace_write' : 'read_only',
            'prompt' => 'synthetic isolation probe'];
}

function ownRequest(World $w, string $title, string $token): string
{
    return reqTool($w, 'request_open', ['title' => $title], $token)['request_id'];
}

test('isolation: own requests work over MCP and REST; foreign ids, events and updates are withheld', function () {
    $w = isolationWorld();
    $owner = ownRequest($w, 'OWNER_PRIVATE_MARKER', $w->client);
    $dad = ownRequest($w, 'Dad request', $w->client2);
    foreach (['request_status', 'request_update', 'request_close'] as $tool) {
        $r = tool($w, $tool, ['request_id' => $owner, 'progress' => 'x', 'outcome' => 'cancelled', 'reason' => 'x'], $w->client2);
        eq(true, $r['isError'], $tool);
        ok(strpos(json_encode($r), 'OWNER_PRIVATE_MARKER') === false, 'private title leaked');
    }
    eq(404, $w->call('GET', "/requests/$owner", $w->client2)->status);
    eq(403, $w->call('POST', "/requests/$owner/supervise", $w->client2, ['action' => 'claim'])->status);
    foreach ([reqTool($w, 'request_list', [], $w->client2), $w->call('GET', '/requests', $w->client2)->json] as $listing) {
        eq([$dad], array_column($listing['requests'], 'request_id'));
    }
    eq($dad, reqTool($w, 'request_status', ['request_id' => $dad], $w->client2)['request_id']);
    eq(200, $w->call('POST', "/requests/$dad/update", $w->client2, ['progress' => 'moving'])->status);
    eq(2, count(reqTool($w, 'request_list')['requests']), 'explicit owner retains shared request access');
    eq($dad, reqTool($w, 'request_status', ['request_id' => $dad])['request_id']);
    eq(200, $w->call('GET', "/requests/$dad", $w->client)->status);
    eq('cancelled', reqTool($w, 'request_close', ['request_id' => $dad, 'outcome' => 'cancelled', 'reason' => 'test finished'], $w->client2)['state']);
});

test('isolation: tasks, results, event logs and cancellation require ownership in REST and MCP', function () {
    $w = isolationWorld();
    $owner = $w->submit(['prompt' => 'OWNER_PRIVATE_MARKER'])->json['task_id'];
    $dad = $w->submit(dadEnvelope(), $w->client2)->json['task_id'];
    $general = \AgentBridge\TokenAuthenticator::issue($w->pdo, $w->ids, $w->clock, 'worker', 'general')['token'];
    foreach ([[$owner, $general, 'OWNER_PRIVATE_MARKER'], [$dad, $w->worker, 'DAD_RESULT']] as $row) {
        list($id, $worker, $text) = $row;
        $lease = $w->call('POST', "/worker/tasks/$id/claim", $worker, ['worker_id' => 'test'])->json['lease_token'];
        eq(200, $w->call('POST', "/worker/tasks/$id/events", $worker,
            ['lease_token' => $lease, 'kind' => 'log', 'message' => $text])->status);
        eq(200, $w->call('POST', "/worker/tasks/$id/complete", $worker,
            ['lease_token' => $lease, 'ok' => true, 'summary' => $text, 'body' => $text, 'details' => ['marker' => $text]])->status);
    }
    eq('DAD_RESULT', tool($w, 'get_agent_task_result', ['task_id' => $dad], $w->client2)['structuredContent']['body']);
    eq('OWNER_PRIVATE_MARKER', tool($w, 'get_agent_task_result', ['task_id' => $owner])['structuredContent']['body']);
    foreach (['', '/result', '/events'] as $suffix) {
        eq(404, $w->call('GET', "/tasks/$owner$suffix", $w->client2)->status);
        eq(200, $w->call('GET', "/tasks/$dad$suffix", $w->client2)->status);
        eq(404, $w->call('GET', "/tasks/$dad$suffix", $w->client)->status);
    }
    eq(404, $w->call('POST', "/tasks/$owner/cancel", $w->client2)->status);
    foreach (['get_agent_task_status', 'get_agent_task_result'] as $tool) {
        eq(true, tool($w, $tool, ['task_id' => $owner], $w->client2)['isError']);
        eq(false, tool($w, $tool, ['task_id' => $dad], $w->client2)['isError']);
        eq(false, tool($w, $tool, ['task_id' => $owner])['isError']);
    }
    eq(403, $w->submit(['agent' => 'codex', 'workspace' => 'agent_blocks', 'operation' => 'implement'], $w->client2)->status);
    eq(201, $w->submit(dadEnvelope('dad-codex'), $w->client2)->status);
});

test('isolation: discovery filters agent names, operations and workspaces at both entry points', function () {
    $w = isolationWorld();
    foreach ([$w->call('GET', '/agents', $w->client2)->json,
              tool($w, 'list_available_agents', [], $w->client2)['structuredContent']] as $out) {
        eq(['dad-codex', 'dad-computer', 'dad-notes'], array_column($out['agents'], 'name'));
        foreach ($out['agents'] as $a) {
            eq($a['name'] === 'dad-notes' ? ['inspect'] : ['inspect', 'implement'], $a['operations']);
            eq([$a['name']], $a['workspaces']);
            eq($a['name'] === 'dad-notes' ? [] : [$a['name']], $a['write_workspaces'] ?? []);
        }
    }
    eq(11, count(tool($w, 'list_available_agents')['structuredContent']['agents']), 'owner discovery preserved');
});

test('isolation: Dad reads his own notes as inspect on dad-notes, and nothing else of anybody else', function () {
    $w = isolationWorld();
    $read = ['agent' => 'dad-notes', 'workspace' => 'dad-notes', 'operation' => 'inspect', 'approval_mode' => 'read_only',
             'prompt' => '{"notes": "read", "note_id": "20261130-173744-2938"}'];
    $ok = $w->submit($read, $w->client2);
    eq(201, $ok->status);
    eq('read_only', $ok->json['approval_mode'] ?? 'read_only');
    // No write on the notes card, under any mode Dad might name.
    eq(403, $w->submit(array_merge($read, ['operation' => 'implement', 'approval_mode' => 'workspace_write']), $w->client2)->status);
    eq(403, $w->submit(array_merge($read, ['approval_mode' => 'workspace_write']), $w->client2)->status);
    // Not the owner's notes agent, not another machine's workspace, not his notes card pointed at a foreign workspace.
    foreach ([['agent' => 'notes', 'workspace' => 'notes'], ['agent' => 'dad-notes', 'workspace' => 'notes'],
              ['agent' => 'notes', 'workspace' => 'dad-notes'], ['agent' => 'bati-desktop', 'workspace' => 'bati-desktop'],
              ['agent' => 'dad-notes', 'workspace' => 'agent_blocks']] as $foreign) {
        eq(403, $w->submit(array_merge($read, $foreign), $w->client2)->status, json_encode($foreign));
    }
    // Only Dad's pinned worker is offered it; the owner still reaches it, as with his other cards.
    $task = $ok->json['task_id'];
    $general = \AgentBridge\TokenAuthenticator::issue($w->pdo, $w->ids, $w->clock, 'worker', 'general')['token'];
    ok($w->call('POST', "/worker/tasks/$task/claim", $general, ['worker_id' => 'general'])->status >= 400, 'unpinned worker claimed Dad note read');
    eq(200, $w->call('POST', "/worker/tasks/$task/claim", $w->worker, ['worker_id' => 'dad'])->status);
    eq(201, $w->submit($read)->status, 'owner access preserved');
});

test('isolation: every MCP family refuses direct forbidden calls even with wildcard device grants', function () {
    $w = isolationWorld();
    $ownerTools = toolNames($w);
    $allowed = ['dad_terminal_diagnostic', 'submit_agent_task', 'get_agent_task_status', 'get_agent_task_result', 'list_available_agents',
                'bridge_alerts', 'bridge_alert_acknowledge', 'request_open', 'request_update', 'request_status', 'request_list', 'request_close'];
    $before = (int) $w->pdo->query('SELECT COUNT(*) FROM tasks')->fetchColumn();
    $tested = [];
    foreach ($ownerTools as $tool) {
        if (in_array($tool, $allowed, true)) { continue; }
        $r = tool($w, $tool, ['task_id' => 't_' . str_repeat('a', 24), 'confirm' => true], $w->client2);
        eq(true, $r['isError'], 'direct call to ' . $tool);
        ok(!isset($r['structuredContent']), 'data leaked by ' . $tool);
        $tested[] = $tool;
    }
    foreach (['browser_', 'chatgpt_', 'notes_', 'notes_upload_', 'scanner_', 'printer_', 'android_', 'bati_'] as $prefix) {
        ok((bool) array_filter($tested, function ($t) use ($prefix) { return strpos($t, $prefix) === 0; }), 'family absent: ' . $prefix);
    }
    eq($before, (int) $w->pdo->query('SELECT COUNT(*) FROM tasks')->fetchColumn(), 'forbidden call queued work');
    eq([], array_values(array_diff(toolNames($w, $w->client2), array_merge($allowed, ['search_agent_memory']))));
    ok(count($tested) > 70, 'tool audit unexpectedly incomplete');
    echo '     MCP audit: ' . count($tested) . " direct restricted calls denied across all families\n";
});

test('isolation: alerts, notices, acknowledgements, resolved alerts and pinned worker snapshots are filtered', function () {
    $w = isolationWorld();
    $ownerRequest = ownRequest($w, 'OWNER_PRIVATE_MARKER', $w->client);
    $dadRequest = ownRequest($w, 'DAD_PUBLIC_MARKER', $w->client2);
    $ownerTask = $w->submit(['prompt' => 'private'])->json['task_id'];
    $dadTask = $w->submit(dadEnvelope(), $w->client2)->json['task_id'];
    $w->clock->t += 700;
    $owner = tool($w, 'bridge_alerts')['structuredContent'];
    $dad = tool($w, 'bridge_alerts', [], $w->client2)['structuredContent'];
    ok(count($dad['alerts']) >= 2, 'own task and request alerts missing');
    eq([], $dad['workers']);
    eq([$dadRequest], array_column($w->call('GET', '/alerts', $w->client2)->json['requests']['open'], 'request_id'));
    eq(1, $dad['requests']['open'], 'the count is of own requests only');
    ok(strpos(json_encode($dad), 'OWNER_PRIVATE_MARKER') === false, 'foreign request leaked in snapshot');
    foreach ($dad['alerts'] as $a) {
        ok($a['task_id'] === $dadTask || ($a['details']['request_id'] ?? null) === $dadRequest, 'foreign alert leaked');
    }
    $foreign = alertOf($owner, 'task_queued_too_long', $ownerTask)['alert_id'];
    eq(true, tool($w, 'bridge_alert_acknowledge', ['alert_id' => $foreign], $w->client2)['isError']);
    eq(404, $w->call('POST', "/alerts/$foreign/ack", $w->client2, [])->status);
    $notice = tool($w, 'list_available_agents', [], $w->client2);
    ok(strpos(json_encode($notice), 'OWNER_PRIVATE_MARKER') === false, 'notice leaked owner alert');
    ok(strpos(json_encode($notice), $ownerTask) === false, 'notice leaked owner task');
    ok(strpos(json_encode($notice), $dadTask) !== false, 'own notice missing');
    eq(array_column($dad['alerts'], 'alert_id'), array_column($w->call('GET', '/alerts', $w->client2)->json['alerts'], 'alert_id'));
    $worker = $w->call('GET', '/alerts', $w->worker)->json;
    eq([], $worker['workers']);
    eq([], $worker['requests']['open']);
    foreach ($worker['alerts'] as $a) { eq($dadTask, $a['task_id']); }
    $own = alertOf($dad, 'task_queued_too_long', $dadTask)['alert_id'];
    eq(false, tool($w, 'bridge_alert_acknowledge', ['alert_id' => $own], $w->client2)['isError']);
    eq(200, $w->call('POST', "/alerts/$foreign/ack", $w->client, [])->status, 'owner ack preserved');
    $w->call('POST', "/tasks/$ownerTask/cancel", $w->client);
    $w->call('POST', "/tasks/$dadTask/cancel", $w->client2);
    $w->clock->t += 31;
    $resolved = tool($w, 'bridge_alerts', [], $w->client2)['structuredContent']['recently_resolved'];
    ok((bool) $resolved, 'own resolved alert missing');
    foreach ($resolved as $a) { ok($a['task_id'] === $dadTask || ($a['details']['request_id'] ?? null) === $dadRequest, 'foreign resolution'); }
});

test('isolation: matching OAuth labels and wildcard viewer names cannot grant a bound principal shared access', function () {
    $v = new AlertViewers(['owner label', '*'], ['dad-id' => ['agents' => ['dad-computer']]]);
    $dad = new Principal('dad-id', 'client', 'owner label');
    eq(true, $v->allows($dad));
    eq(false, $v->shared($dad));
    eq(false, $v->visible($dad, ['task_id' => null, 'kind' => 'worker_silent', 'details' => []]));
    eq(true, (new AlertViewers(['dad-id'], ['dad-id' => []]))->shared($dad), 'explicit existing owner preserved');
});

test('isolation: real OAuth grants with identical names keep separate request and task ownership', function () {
    $o = new OAuthWorld();
    list(, , $ownerToken) = $o->connect();
    list(, , $dadToken) = $o->connect();
    $owner = $ownerToken->json['access_token'];
    $dad = $dadToken->json['access_token'];
    $ids = $o->w->pdo->query('SELECT id FROM oauth_grants ORDER BY rowid')->fetchAll(\PDO::FETCH_COLUMN);
    $o->w->rebuild(['alert_viewers' => [$ids[0]], 'client_scopes' => [
        $ids[0] => ['sender' => 'chatgpt-bridge'],
        $ids[1] => ['sender' => 'chatgpt-bridge', 'agents' => ['hello-world'], 'workspaces' => ['agent_blocks'], 'operations' => ['inspect']]]]);
    $a = ownRequest($o->w, 'OWNER_PRIVATE_MARKER', $owner);
    $b = ownRequest($o->w, 'Dad request', $dad);
    eq([$b], array_column(reqTool($o->w, 'request_list', [], $dad)['requests'], 'request_id'));
    eq(2, count(reqTool($o->w, 'request_list', [], $owner)['requests']));
    eq(404, $o->w->call('GET', "/requests/$a", $dad)->status);
    $task = $o->w->submit([], $owner)->json['task_id'];
    eq(404, $o->w->call('GET', "/tasks/$task/result", $dad)->status);
    eq(true, tool($o->w, 'search_agent_memory', ['query' => 'private'], $dad)['isError']);
    eq(0, (int) $o->w->pdo->query('SELECT COUNT(*) FROM oauth_grants WHERE revoked != 0')->fetchColumn());
});

test('isolation: own request cannot reveal shared print outbox document names', function () {
    $w = printWorld(['alert_viewers' => ['test client']]);
    discoverOutbox($w, SCAN_ONLY_OUTBOX);
    $id = $w->pdo->query("SELECT id FROM api_tokens WHERE label = 'other client'")->fetchColumn();
    $w->rebuild(['client_scopes' => [$id => ['sender' => 'chatgpt-bridge', 'agents' => ['dad-codex']]]]);
    $args = ['title' => 'Print an unrelated file', 'deliverables' => [
        ['label' => 'file', 'agent' => 'printer', 'operation' => 'print', 'match' => 'unmatched']]];
    $owner = reqTool($w, 'request_open', $args);
    $dad = reqTool($w, 'request_open', $args, $w->client2);
    $privateName = SCAN_ONLY_OUTBOX['documents'][0]['name'];
    ok(strpos(json_encode($owner), $privateName) !== false, 'owner outbox access changed');
    ok(strpos(json_encode($dad), $privateName) === false, 'shared document name leaked');
    $w->clock->t += 700;
    ok(strpos(json_encode(tool($w, 'bridge_alerts', [], $w->client2)), $privateName) === false, 'document name leaked through alert');
});

test('isolation: request evidence cannot correlate a different account task or forged link', function () {
    $w = printWorld(['alert_viewers' => ['test client', 'other client']]);
    $request = ownRequest($w, 'owner request', $w->client);
    $task = queuePrint($w);
    list(, $lease) = claimTask($w, $task);
    completeTask($w, $task, $lease, ['job' => ['state' => 'submitted_to_spooler']]);
    $other = $w->submit(['prompt' => 'unrelated'], $w->client2)->json['task_id'];
    $w->pdo->prepare('INSERT OR IGNORE INTO request_tasks (request_id,task_id,linked_at) VALUES(?,?,?)')->execute([$request, $other, $w->clock->now()]);
    $w->pdo->prepare('UPDATE tasks SET agent=?,operation=?,prompt=?,state=? WHERE id=?')->execute(['printer', 'print_status', 'job=' . $task, 'succeeded', $other]);
    $w->pdo->prepare('INSERT INTO task_results(task_id,ok,summary,body,performer,details,completed_at) VALUES(?,?,?,?,?,?,?)')
        ->execute([$other, 1, 'FOREIGN_MARKER', 'FOREIGN_MARKER', 'test', '{"job":{"state":"completed_per_spooler"}}', $w->clock->now()]);
    $rows = (new SqliteRequestStore($w->pdo))->tasks($request);
    eq([$task], array_column($rows, 'id'), 'foreign child link accepted');
    eq(null, $rows[0]['check_details'], 'cross-account print status evidence leaked');
});

test('Dad diagnostic uses the scoped inspect lane and refuses arbitrary commands', function () {
    $w = isolationWorld();
    $name = 'dad_terminal_diagnostic';
    ok(in_array($name, toolNames($w, $w->client2), true), 'diagnostic listed');
    foreach ([[], ['command' => 'df -h; id'], ['command' => ['uptime']], ['command' => 'uptime', 'argv' => []]] as $args) {
        eq(true, tool($w, $name, $args, $w->client2)['isError']);
    }
    foreach (\AgentBridge\DadDiagnosticTools::COMMANDS as $command) {
        $result = tool($w, $name, ['command' => $command], $w->client2);
        eq(false, $result['isError']);
        eq('queued', $result['structuredContent']['state']);
        ok(isset($result['structuredContent']['task_id']), 'dispatch receipt');
        eq(false, $result['structuredContent']['ready']);
    }
});

test('Lady Cash requires a card and only accepts fixed browser commands', function () {
    $name = 'lady_cash_control';
    $w = isolationWorld();
    ok(!in_array($name, toolNames($w, $w->client2), true), 'hidden without card');
    $w = isolationWorld(true);
    eq(true, tool($w, $name, ['command' => 'eval'], $w->client2)['isError']);
    foreach (\AgentBridge\LadyCashTools::COMMANDS as $cmd) {
        $result = tool($w, $name, ['command' => $cmd], $w->client2);
        eq('queued', $result['structuredContent']['state']);
    }
});
