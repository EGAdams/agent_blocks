<?php
declare(strict_types=1);

namespace AgentBridge\Tests;

use AgentBridge\MonitorAuthenticator;
use AgentBridge\SocketTaskSignal;
use AgentBridge\TaskFeed;
use AgentBridge\TaskStream;
use AgentBridge\WorkerPins;

/** Opens a stream and collects what it sends, until $until says stop. */
function listenTo(TaskStream $stream, ?int $after, callable $until): array
{
    $got = [];
    ($stream->open($after)->stream)(function (array $message) use (&$got, $until): bool {
        $got[] = $message;
        return !$until($message, $got);
    });
    return $got;
}

function wakeDir(): string
{
    $dir = sys_get_temp_dir() . '/bw' . bin2hex(random_bytes(4));
    register_shutdown_function(function () use ($dir) {
        array_map('unlink', glob($dir . '/wake/*') ?: []);
        if (is_dir($dir . '/wake')) {
            rmdir($dir . '/wake');
        }
        array_map('unlink', glob($dir . '/*') ?: []);
        @rmdir($dir);
    });
    return $dir;
}

test('stream: changes of state arrive in order, a reconnect misses and repeats nothing, and no prompt is sent', function () {
    [$w]    = pinWorld();
    $stream = new TaskStream(new TaskFeed($w->pdo, new WorkerPins(['w' => ['cashy-r46']])), new SocketTaskSignal(wakeDir()), 1.0, 0.2);
    $first  = $w->submit()->json['task_id'];
    $w->clock->t++;
    $second = cashyTask($w);
    $got    = listenTo($stream, 0, function ($m) { return $m['type'] === 'beat'; });
    eq(['hello', 'task', 'task', 'beat'], array_column($got, 'type'));
    eq([[$first, 'queued', 'general'], [$second, 'queued', 'cashy-r46']],
       array_map(function ($m) { return [$m['task_id'], $m['state'], $m['lane']]; }, array_slice($got, 1, 2)));
    ok(strpos(json_encode($got), 'prompt') === false && strpos(json_encode($got), 'message') === false, 'states only');
    $w->call('POST', "/tasks/$first/cancel", $w->client, []);
    $next = listenTo($stream, $got[3]['seq'], function ($m) { return $m['type'] === 'task'; });
    eq([$first, 'cancelled'], [$next[1]['task_id'], $next[1]['state']], 'what happened while away, and only that');
    eq($next[1]['seq'], listenTo($stream, null, function () { return true; })[0]['seq'], 'without a place to start from, from now on');
});

test('stream: a notice wakes a waiting listener at once, and dead listeners are cleared away', function () {
    $dir      = wakeDir();
    $signal   = new SocketTaskSignal($dir, 1);
    $listener = $signal->listen();
    $signal->notify();
    $t = microtime(true);
    $listener->wait(5.0);
    ok(microtime(true) - $t < 1.0, 'woken');
    $t = microtime(true);
    $listener->wait(0.2);
    ok(microtime(true) - $t >= 0.15, 'one notice wakes it once');
    unset($listener);
    $listener = null;
    touch($dir . '/dead.sock');
    $signal->notify();
    ok(!file_exists($dir . '/dead.sock'), 'a socket nobody holds is removed');
});

test('stream: a new stream takes the oldest one\'s place, so a client that hung up cannot lock itself out', function () {
    $signal = new SocketTaskSignal(wakeDir(), 1);
    $old    = $signal->listen();
    ok($old->wait(0.0), 'alone, it stays');
    $new    = $signal->listen();
    $t      = microtime(true);
    ok(!$old->wait(5.0) && microtime(true) - $t < 1.0, 'the old one ends at once');
    $old->close();
    ok($new->wait(0.0), 'and the new one stays');
});

test('stream: only a monitor token may open one', function () {
    $w = new World();
    foreach ([null, $w->client, $w->worker] as $token) {
        eq(401, $w->call('GET', '/monitor/stream', $token)->status);
    }
    $watch = MonitorAuthenticator::issue($w->pdo, $w->ids, $w->clock, 'live')['token'];
    eq(404, $w->call('GET', '/monitor/stream', $watch)->status, 'a gateway with no data folder has no stream');
});

/** Adds the Dad lane without changing the other test worker's pins. */
function dadWakeWorld(): array
{
    $dir = wakeDir();
    $w = new World(['database' => $dir . '/bridge.sqlite']);
    $w->config['agents'][] = [
        'name' => 'dad-codex', 'display_name' => 'Dad Codex', 'description' => 'Fixture',
        'operations' => ['inspect'], 'workspaces' => ['dad-codex'],
    ];
    \AgentBridge\SqliteAgentRegistry::seed($w->pdo, $w->config['agents']);
    $dad = \AgentBridge\TokenAuthenticator::issue($w->pdo, $w->ids, $w->clock, 'worker', 'Dad fixture');
    $w->rebuild(['worker_pins' => [$dad['id'] => ['dad-codex']]]);
    return [$w, $dad['token'], $dir];
}

function queueDad(World $w): string
{
    $result = $w->submit(['agent' => 'dad-codex', 'workspace' => 'dad-codex', 'operation' => 'inspect']);
    eq(201, $result->status);
    return $result->json['task_id'];
}

test('worker wakes: auth, lane scoping, and no task data', function () {
    [$w, $dad] = dadWakeWorld();
    eq(401, $w->call('GET', '/worker/task-wakes', null)->status);
    eq(403, $w->call('GET', '/worker/task-wakes', $w->client)->status);
    eq(403, $w->call('GET', '/worker/task-wakes', $w->worker)->status);
    $stream = $w->call('GET', '/worker/task-wakes', $dad);
    eq(200, $stream->status);
    $frames = [];
    ($stream->stream)(function ($frame) use ($w, &$frames) {
        $frames[] = $frame;
        if ($frame === ['type' => 'ready']) {
            $w->submit();  // Other lane
            queueDad($w);
        }
        return count($frames) < 2;
    });
    eq([['type' => 'ready'], ['type' => 'task_available']], $frames);
});

test('claim-next: receipt replay keeps the same lease, and an unconfirmed expiry returns the attempt', function () {
    [$w, $dad] = dadWakeWorld();
    $id = queueDad($w);
    $other = queueDad($w);
    $path = '/worker/tasks/claim-next';
    $body = ['worker_id' => 'fixture', 'claim_token' => str_repeat('A', 43)];
    eq(403, $w->call('POST', $path, $w->worker, $body)->status);
    $first = $w->call('POST', $path, $dad, $body);
    eq($id, $first->json['task_id']);
    eq($first->json, $w->call('POST', $path, $dad, $body)->json);
    eq('queued', $w->call('GET', "/tasks/$other", $w->client)->json['state']);
    eq(409, $w->call('POST', "/worker/tasks/$id/claim", $dad, $body)->status);
    $w->clock->t += 61;
    $stream = $w->call('GET', '/worker/task-wakes', $dad);
    $frames = [];
    ($stream->stream)(function ($frame) use (&$frames) {
        $frames[] = $frame['type'];
        return count($frames) < 2;
    });
    eq(['ready', 'task_available'], $frames);
    eq(204, $w->call('POST', $path, $dad, $body)->status, 'expired receipt remains idempotent');
    $body['claim_token'] = str_repeat('B', 43);
    $second = $w->call('POST', $path, $dad, $body)->json;
    eq($id, $second['task_id']);
    eq(1, $second['attempt']);
    eq(409, $w->call('POST', "/worker/tasks/$id/heartbeat", $dad, ['lease_token' => $first->json['lease_token']])->status);
    eq(200, $w->call('POST', "/worker/tasks/$id/heartbeat", $dad, ['lease_token' => $second['lease_token']])->status);
    $w->clock->t += 61;
    $body['claim_token'] = str_repeat('C', 43);
    $third = $w->call('POST', $path, $dad, $body)->json;
    eq(2, $third['attempt']);
    eq(200, $w->call('POST', "/worker/tasks/$id/complete", $dad, ['lease_token' => $third['lease_token'], 'ok' => true])->status);
    eq(204, $w->call('POST', $path, $dad, $body)->status, 'settled receipt remains idempotent');
    eq('queued', $w->call('GET', "/tasks/$other", $w->client)->json['state']);
});
