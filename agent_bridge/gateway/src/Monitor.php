<?php
declare(strict_types=1);

namespace AgentBridge;

use PDO;

/**
 * Read-only logins for programs that watch the Bridge, such as the ADW supervisor.
 *
 * Only MonitorRoutes asks this authenticator, and every other route asks one that has never heard of these
 * tokens. So a leaked monitor token can read the queue's outline and the alerts, and can do nothing.
 */
final class MonitorAuthenticator implements ITaskAuthenticator
{
    /** @var PDO */ private $pdo;

    public function __construct(PDO $pdo)
    {
        $this->pdo = $pdo;
    }

    public function authenticate(Request $request): ?Principal
    {
        if (!preg_match('/^Bearer\s+([A-Za-z0-9_-]{20,200})$/', trim($request->header('authorization')), $m)) {
            return null;
        }
        $stmt = $this->pdo->prepare('SELECT id, label FROM monitor_tokens WHERE token_hash = ? AND revoked = 0');
        $stmt->execute([hash('sha256', $m[1])]);
        $row = $stmt->fetch();
        return $row ? new Principal((string) $row['id'], 'monitor', (string) $row['label']) : null;
    }

    /** Creates a token, stores its hash, and returns the token. Used by bin/issue_token.php. */
    public static function issue(PDO $pdo, IIdGenerator $ids, IClock $clock, string $label): array
    {
        $token = $ids->newSecret();
        $id    = $ids->newId('m_');
        $pdo->prepare('INSERT INTO monitor_tokens (id, token_hash, label, created_at) VALUES (?, ?, ?, ?)')
            ->execute([$id, hash('sha256', $token), $label, $clock->now()]);
        return ['id' => $id, 'token' => $token];
    }
}

/** GET /monitor/queue, /monitor/watch and /monitor/stream. None of them claims, recovers or changes a task. */
final class MonitorRoutes
{
    /** @var ITaskAuthenticator */ private $auth;
    /** @var QueueInventory */     private $queue;
    /** @var AlertWatch */         private $watch;
    /** @var TaskStream|null */    private $stream;
    /** @var FailureFeed|null */   private $failures;

    public function __construct(ITaskAuthenticator $auth, QueueInventory $queue, AlertWatch $watch, ?TaskStream $stream = null,
                                ?FailureFeed $failures = null)
    {
        $this->failures = $failures;
        $this->auth  = $auth;
        $this->queue = $queue;
        $this->watch = $watch;
        $this->stream = $stream;
    }

    public function handle(Request $request, string $method, string $path): Response
    {
        if ($this->auth->authenticate($request) === null) {
            throw new BridgeError(401, 'unauthenticated', 'a valid monitor token is required');
        }
        if ($method !== 'GET') {
            throw new BridgeError(405, 'method_not_allowed', 'method not allowed');
        }
        switch ($path) {
            case '/monitor/queue': return new Response(200, $this->queue->read());
            case '/monitor/watch': return new Response(200, $this->watch->outline());
        }
        if ($path === '/monitor/failures' && $this->failures !== null) {
            return new Response(200, $this->failures->read(
                isset($request->query['since']) ? (int) $request->query['since'] : null,
                isset($request->query['limit']) ? (int) $request->query['limit'] : FailureFeed::LIMIT));
        }
        if ($path === '/monitor/stream' && $this->stream !== null) {
            return $this->stream->open(isset($request->query['after']) ? max(0, (int) $request->query['after']) : null);
        }
        throw new BridgeError(404, 'not_found', 'no such endpoint');
    }
}
