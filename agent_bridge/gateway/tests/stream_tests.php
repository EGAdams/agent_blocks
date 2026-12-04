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
