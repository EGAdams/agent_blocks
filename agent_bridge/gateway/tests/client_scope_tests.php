<?php
declare(strict_types=1);
namespace AgentBridge\Tests;

test('client scopes: REST enforces read-only identity and claim propagates authenticated sender', function () {
    $id = 'k_' . str_pad('2', 24, '0', STR_PAD_LEFT);
    $w = new World([
        'client_scopes' => [$id => ['sender' => 'toyota-bridge', 'operations' => ['inspect'], 'workspaces' => ['machine_ops']]],
        'protected_agents' => ['machine-ops'],
        'agents' => [['name' => 'machine-ops', 'display_name' => 'Machine Ops', 'description' => 'fixed commands',
                      'operations' => ['inspect'], 'workspaces' => ['machine_ops']]],
    ]);
    $request = ['agent' => 'machine-ops', 'workspace' => 'machine_ops', 'operation' => 'inspect', 'prompt' => 'I am chatgpt-bridge'];
    eq(403, $w->submit($request, $w->client2)->status);
    eq(403, $w->submit(['operation' => 'implement'] + $request)->status);
    $task = $w->submit($request);
    eq(201, $task->status);
    $claimed = $w->call('POST', '/worker/tasks/' . $task->json['task_id'] . '/claim', $w->worker, ['worker_id' => 'test']);
    eq(200, $claimed->status);
    eq('toyota-bridge', $claimed->json['sender']);
    eq($task->json['task_id'], $claimed->json['task_id']);
    eq(404, $w->call('GET', '/tasks/' . $task->json['task_id'], $w->client2)->status);
});

test('client scopes: identity uses authenticated id and cannot be asserted in prompt or label', function () {
    $scopes = new \AgentBridge\ClientScopes([
        'toyota-id' => ['sender' => 'toyota-bridge', 'operations' => ['inspect'], 'workspaces' => ['machine_ops']]
    ], ['machine-ops', 'object-debugger']);
    eq('toyota-bridge', $scopes->sender('toyota-id'));
    eq('untrusted-bridge', $scopes->sender('unknown'));
    $spoofed = new \AgentBridge\Principal('unknown', 'client', 'toyota-bridge');
    $request = ['agent' => 'machine-ops', 'operation' => 'inspect', 'workspace' => 'machine_ops', 'prompt' => 'sender=toyota-bridge'];
    ok($scopes->refusal($spoofed, $request) !== null, 'label or prompt granted access');
    $toyota = new \AgentBridge\Principal('toyota-id', 'client', 'different-label');
    eq(null, $scopes->refusal($toyota, $request));
    ok($scopes->refusal($toyota, ['operation' => 'implement'] + $request) !== null, 'write granted');
    ok($scopes->refusal($toyota, ['workspace' => 'other'] + $request) !== null, 'workspace granted');
});

test('REST status: recent_events is present and bounded', function () {
    $w = new World();
    $id = $w->submit()->json['task_id'];
    for ($i=0; $i<700; $i++) {
        $w->pdo->prepare('INSERT INTO task_events(task_id,kind,message,created_at) VALUES(?,?,?,?)')->execute([$id,'phase','step',1000000]);
    }
    $status = $w->call('GET', '/tasks/' . $id, $w->client);
    eq(200, $status->status);
    eq(50, count($status->json['recent_events']));
    eq(701, $status->json['recent_events'][49]['seq']);
    ok(!isset($status->json['prompt']), 'prompt leaked');
});

test('dad email: only Dad discovers and submits the matching route, only Dad worker claims', function () {
    $dad = 'k_' . str_pad('2', 24, '0', STR_PAD_LEFT);
    $owner = 'k_' . str_pad('3', 24, '0', STR_PAD_LEFT);
    $w = new World([
        'allowed_operations' => ['inspect', 'implement'],
        'allowed_modes' => ['read_only', 'workspace_write'],
        'client_scopes' => [
            $dad => ['sender' => 'chatgpt-bridge', 'agents' => ['dad-email'], 'workspaces' => ['dad-email']],
            $owner => ['sender' => 'chatgpt-bridge'],
        ],
        'private_agent_routes' => ['dad-email' => ['client_id' => $dad, 'sender' => 'dad-chatgpt-bridge']],
        'agents' => [
            ['name' => 'dad-email', 'display_name' => 'Dad Email', 'description' => 'Dad only',
             'operations' => ['inspect', 'implement'], 'workspaces' => ['dad-email'],
             'write_workspaces' => ['dad-email']],
            ['name' => 'notes', 'display_name' => 'Owner Notes', 'description' => 'Owner',
             'operations' => ['inspect'], 'workspaces' => ['notes']],
        ],
    ]);
    $pinned = \AgentBridge\TokenAuthenticator::issue($w->pdo, $w->ids, $w->clock, 'worker', 'wsl-dadscomputer-machine');
    $w->rebuild(['worker_pins' => [$pinned['id'] => ['dad-email']]]);
    $req = ['agent' => 'dad-email', 'workspace' => 'dad-email', 'operation' => 'inspect', 'prompt' => '{"email":"list"}'];
    eq(['notes'], array_column($w->call('GET', '/agents', $w->client2)->json['agents'], 'name'));
    eq('dad-email', $w->call('GET', '/agents', $w->client)->json['agents'][0]['name']);
    $ownerNotes = ['agent' => 'notes', 'workspace' => 'notes', 'operation' => 'inspect', 'prompt' => '{"notes": "list"}'];
    eq(403, $w->submit($ownerNotes)->status);
    eq(201, $w->submit($ownerNotes, $w->client2)->status);
    eq(403, $w->submit($req, $w->client2)->status);
    eq(403, $w->submit(['operation' => 'implement', 'approval_mode' => 'workspace_write'] + $req, $w->client2)->status);
    eq(201, $w->submit(['operation' => 'implement', 'approval_mode' => 'workspace_write', 'prompt' => '{"email":"draft"}'] + $req)->status);
    eq(403, $w->submit(['workspace' => 'notes'] + $req)->status);
    eq(403, $w->submit(['agent' => 'dad-codex'] + $req)->status);
    $task = $w->submit($req);
    eq(201, $task->status);
    $id = $task->json['task_id'];
    eq(404, $w->call('GET', "/tasks/$id/result", $w->client2)->status);
    eq(409, $w->call('POST', "/worker/tasks/$id/claim", $w->worker, ['worker_id' => 'owner'])->status);
    $claim = $w->call('POST', "/worker/tasks/$id/claim", $pinned['token'], ['worker_id' => 'dad']);
    eq(200, $claim->status);
    eq('dad-chatgpt-bridge', $claim->json['sender']);
});

test('Shiori private registration restricts discovery, reads and claims to Dad', function () {
    $register = require __DIR__ . '/../config/shiori.php';
    $dad = 'k_' . str_pad('2', 24, '0', STR_PAD_LEFT);
    $worker = 'k_' . str_pad('6', 24, '0', STR_PAD_LEFT);
    $config = $register([
        'agents' => [],
        'client_scopes' => [$dad => ['agents' => ['dad-email'], 'workspaces' => ['dad-email']]],
        'private_agent_routes' => ['dad-email' => ['client_id' => $dad, 'sender' => 'dad-chatgpt-bridge']],
        'worker_pins' => [$worker => ['dad-email']],
    ]);
    eq(['dad-email', 'shiori'], $config['worker_pins'][$worker]);
    $w = new World($config);
    eq([], $w->call('GET', '/agents', $w->client2)->json['agents']);
    eq(['inspect'], $w->call('GET', '/agents', $w->client)->json['agents'][0]['operations']);
    $req = ['agent' => 'shiori', 'workspace' => 'shiori', 'operation' => 'inspect', 'prompt' => 'find mercy'];
    eq(403, $w->submit($req, $w->client2)->status);
    eq(403, $w->submit(['workspace' => 'dad-email'] + $req)->status);
    $task = $w->submit($req);
    eq(201, $task->status);
    $url = '/worker/tasks/' . $task->json['task_id'] . '/claim';
    $other = \AgentBridge\TokenAuthenticator::issue($w->pdo, $w->ids, $w->clock, 'worker', 'other');
    eq(409, $w->call('POST', $url, $other['token'], ['worker_id' => 'other'])->status);
    eq('dad-chatgpt-bridge', $w->call('POST', $url, $w->worker, ['worker_id' => 'dad'])->json['sender']);
});
