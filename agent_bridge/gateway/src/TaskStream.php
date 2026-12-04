<?php
declare(strict_types=1);

namespace AgentBridge;

use PDO;

/** Says that the queue moved. A false alarm is fine: the listener reads the ledger and decides for itself. */
interface ITaskSignal
{
    public function notify(): void;

    public function listen(): ITaskListener;
}

interface ITaskListener
{
    /** Returns when the signal fires, or after $seconds. False once a newer stream has taken this one's place. */
    public function wait(float $seconds): bool;

    public function close(): void;
}

/** The signal as one Unix datagram socket per open stream, in a folder only this account can reach. */
final class SocketTaskSignal implements ITaskSignal
{
    /** @var string */ private $dir;
    /** @var int each open stream holds one PHP process, and the host shares those with the rest of the site */
    private $maxStreams;

    public function __construct(string $dir, int $maxStreams = 2)
    {
        $this->dir        = $dir;
        $this->maxStreams = $maxStreams;
    }

    public function notify(): void
    {
        foreach ($this->sockets() as $path) {
            $this->poke($path);
        }
    }

    public function listen(): ITaskListener
    {
        if (!is_dir($this->dir)) {
            @mkdir($this->dir, 0700, true);
        }
        $this->makeRoom();
        return new SocketTaskListener($this->dir . '/' . bin2hex(random_bytes(6)) . '.sock');
    }

    /** The web server does not say when a client hangs up, so the oldest streams may be talking to nobody. */
    private function makeRoom(): void
    {
        $open = array_values(array_filter($this->sockets(), [$this, 'poke']));
        usort($open, function (string $a, string $b): int { return (int) @filemtime($a) <=> (int) @filemtime($b); });
        foreach (array_slice($open, 0, max(0, count($open) - $this->maxStreams + 1)) as $path) {
            $peer = @stream_socket_client('udg://' . $path, $code, $message, 1);
            @unlink($path);                     // first, so the listener finds it gone when the notice wakes it
            if ($peer !== false) {
                stream_set_blocking($peer, false);
                @fwrite($peer, '1');
                fclose($peer);
            }
        }
    }

    private function sockets(): array
    {
        return glob($this->dir . '/*.sock') ?: [];
    }

    /** False, and the socket file removed, when nothing listens there any more. */
    private function poke(string $path): bool
    {
        $peer = @stream_socket_client('udg://' . $path, $code, $message, 1);
        if ($peer === false) {
            @unlink($path);
            return false;
        }
        stream_set_blocking($peer, false);
        @fwrite($peer, '1');                    // a full buffer means the listener is already due to wake
        fclose($peer);
        return true;
    }
}

final class SocketTaskListener implements ITaskListener
{
    /** @var string */   private $path;
    /** @var resource */ private $socket;

    public function __construct(string $path)
    {
        $socket = @stream_socket_server('udg://' . $path, $code, $message, STREAM_SERVER_BIND);
        if ($socket === false) {
            throw new BridgeError(503, 'stream_unavailable', 'this host cannot open a live stream');
        }
        stream_set_blocking($socket, false);
        $this->path   = $path;
        $this->socket = $socket;
        register_shutdown_function([$this, 'close']);       // a client that hangs up ends the script mid-loop
    }

    public function wait(float $seconds): bool
    {
        $read  = [$this->socket];
        $write = $except = null;
        if (@stream_select($read, $write, $except, (int) $seconds, (int) (fmod($seconds, 1.0) * 1000000))) {
            while ((string) @stream_socket_recvfrom($this->socket, 64) !== '') {
            }
        }
        clearstatcache(true, $this->path);
        return file_exists($this->path);
    }

    public function close(): void
    {
        @unlink($this->path);
    }
}

/** No live streams: the tests, and any gateway without a data folder. */
final class NoTaskSignal implements ITaskSignal
{
    public function notify(): void
    {
    }

    public function listen(): ITaskListener
    {
        throw new BridgeError(404, 'not_found', 'no such endpoint');
    }
}

/** Last in the submit workflow, so a worker is woken only once the task is queued and filed under its request. */
final class AnnounceTaskPhase implements ISubmitPhase
{
    /** @var ITaskSignal */ private $signal;

    public function __construct(ITaskSignal $signal)
    {
        $this->signal = $signal;
    }

    public function name(): string { return 'AnnounceTask'; }

    public function run(SubmitContext $context): void
    {
        $this->signal->notify();
    }
}

/** Every task's changes of state, in ledger order. No prompt, no reason and no result. */
final class TaskFeed
{
    const STATES = [TaskState::QUEUED, TaskState::RUNNING, TaskState::SUCCEEDED, TaskState::FAILED, TaskState::CANCELLED];

    /** @var PDO */        private $pdo;
    /** @var WorkerPins */ private $pins;

    public function __construct(PDO $pdo, WorkerPins $pins)
    {
        $this->pdo  = $pdo;
        $this->pins = $pins;
    }

    public function newest(): int
    {
        return (int) $this->pdo->query('SELECT COALESCE(MAX(seq), 0) FROM task_events')->fetchColumn();
    }

    public function after(int $seq, int $limit = 200): array
    {
        $stmt = $this->pdo->prepare(
            "SELECT e.seq, e.task_id, e.message, e.created_at, t.agent, t.workspace, t.operation
               FROM task_events e JOIN tasks t ON t.id = e.task_id
              WHERE e.seq > ? AND e.kind = 'state' ORDER BY e.seq LIMIT " . $limit);
        $stmt->execute([$seq]);
        $pinned = $this->pins->pinned();
        $events = [];
        foreach ($stmt->fetchAll() as $row) {
            $state = (string) strtok((string) $row['message'], ' :');
            if (in_array($state, self::STATES, true)) {
                $events[] = ['type' => 'task', 'seq' => (int) $row['seq'], 'task_id' => $row['task_id'], 'state' => $state,
                             'agent' => $row['agent'], 'operation' => $row['operation'], 'workspace' => $row['workspace'],
                             'lane' => in_array($row['workspace'], $pinned, true) ? $row['workspace'] : 'general',
                             'at' => (int) $row['created_at']];
            }
        }
        return $events;
    }
}

/**
 * GET /monitor/stream?after=<seq>: one answer that stays open and gets a line whenever a task changes state.
 *
 * The ledger is the source of truth. A client keeps the last `seq` it handled and gives it back when it
 * reconnects, so nothing is missed and nothing needs to be repeated. This host cannot speak WebSocket.
 */
final class TaskStream
{
    const PAGE = 200;

    /** @var TaskFeed */    private $feed;
    /** @var ITaskSignal */ private $signal;
    /** @var float */       private $lifetime;
    /** @var float */       private $beat;

    public function __construct(TaskFeed $feed, ITaskSignal $signal, float $lifetime = 600.0, float $beat = 20.0)
    {
        $this->feed     = $feed;
        $this->signal   = $signal;
        $this->lifetime = $lifetime;
        $this->beat     = $beat;
    }

    public function open(?int $after): Response
    {
        $listener = $this->signal->listen();        // before the first read, so nothing falls between the two
        return Response::stream(function (callable $send) use ($listener, $after) {
            try {
                $this->run($listener, $send, $after);
            } finally {
                $listener->close();
            }
        });
    }

    /** @param callable $send takes one message, and answers false once the client has gone */
    private function run(ITaskListener $listener, callable $send, ?int $after): void
    {
        $newest = $this->feed->newest();
        $seq    = $after === null || $after > $newest ? $newest : $after;
        $end    = microtime(true) + $this->lifetime;
        $send(['type' => 'hello', 'seq' => $seq, 'newest' => $newest]);
        while (microtime(true) < $end) {
            do {
                $events = $this->feed->after($seq, self::PAGE);
                foreach ($events as $event) {
                    if (!$send($event)) {
                        return;
                    }
                    $seq = $event['seq'];
                }
            } while (count($events) > 0);
            $due = microtime(true) + $this->beat;
            if (!$listener->wait($this->beat)) {
                return;
            }
            if (microtime(true) >= $due && !$send(['type' => 'beat', 'seq' => $seq])) {
                return;
            }
        }
        $send(['type' => 'bye', 'seq' => $seq]);
    }
}
