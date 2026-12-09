<?php
declare(strict_types=1);

namespace AgentBridge;

use PDO;

/**
 * GET /monitor/failures: every task that failed since a time, and every submit a prompt contract refused, as one
 * record each, for the programs that learn from failures (SQMC's Failure Triage writes them into the shared
 * LanceDB lessons). Read-only, behind a monitor token, like the rest of /monitor.
 *
 * A record carries what a lesson needs and nothing more: the job id, the client that sent it, the agent,
 * operation and workspace, the machine (the worker token's label), the error, the times, the alert raised about
 * it and whether its notice was delivered, and the first later success of the same agent and operation for the
 * same client -- the evidence that a corrected request went through. Never a prompt and never a result body:
 * those can hold what was asked of a bank or a note, and a lesson needs the shape of the mistake, not its content.
 */
final class FailureFeed
{
    const LIMIT = 200;
    const WEEK  = 7 * 86400;

    /** @var PDO */              private $pdo;
    /** @var QueueWatchPolicy */ private $policy;
    /** @var IClock */           private $clock;

    public function __construct(PDO $pdo, QueueWatchPolicy $policy, IClock $clock)
    {
        $this->pdo    = $pdo;
        $this->policy = $policy;
        $this->clock  = $clock;
    }

    public function read(?int $since = null, int $limit = self::LIMIT): array
    {
        $now   = $this->clock->now();
        $since = $since === null ? $now - self::WEEK : max(0, $since);
        $limit = max(1, min(self::LIMIT, $limit));

        $stmt = $this->pdo->prepare(SqliteWatchSource::FAILED . ' WHERE t.state = ? AND t.updated_at >= ? ORDER BY t.updated_at LIMIT ?');
        $stmt->bindValue(1, TaskState::FAILED);
        $stmt->bindValue(2, $since, PDO::PARAM_INT);
        $stmt->bindValue(3, $limit + 1, PDO::PARAM_INT);
        $stmt->execute();
        $rows = $stmt->fetchAll(PDO::FETCH_ASSOC);

        $out = [];
        foreach (array_slice($rows, 0, $limit) as $task) {
            $c = $this->policy->failure($task);
            if ($c !== null) {
                $out[] = $this->record($c, (string) $task['client_id'], (bool) $task['in_request'],
                                       $this->alert(QueueWatchPolicy::failureKey((string) $task['id'])));
            }
        }
        $stmt = $this->pdo->prepare("SELECT * FROM alerts WHERE kind = 'prompt_contract' AND raised_at >= ?
                                     ORDER BY raised_at LIMIT ?");
        $stmt->bindValue(1, $since, PDO::PARAM_INT);
        $stmt->bindValue(2, $limit + 1, PDO::PARAM_INT);
        $stmt->execute();
        $refusals = $stmt->fetchAll(PDO::FETCH_ASSOC);
        foreach (array_slice($refusals, 0, $limit) as $a) {
            $d   = json_decode((string) $a['details'], true) ?: [];
            $c   = ['kind' => 'prompt_contract', 'task_id' => null, 'problem' => $a['problem'],
                    'recommended_action' => $a['recommended_action'], 'details' => $d];
            $out[] = $this->record($c, (string) ($d['client_id'] ?? ''), false, $a);
        }
        usort($out, function ($x, $y) { return $x['failed_at'] <=> $y['failed_at']; });
        return ['now' => $now, 'since' => $since, 'complete' => count($rows) <= $limit && count($refusals) <= $limit,
                'failures' => $out];
    }

    private function record(array $c, string $clientId, bool $inRequest, ?array $alert): array
    {
        $d        = $c['details'];
        $failedAt = (int) ($d['failed_at'] ?? 0);
        return ['kind' => $c['kind'], 'task_id' => $c['task_id'], 'client' => $this->label($clientId),
                'agent' => (string) ($d['agent'] ?? ''), 'operation' => (string) ($d['operation'] ?? ''),
                'workspace' => (string) ($d['workspace'] ?? ''), 'machine' => (string) ($d['machine'] ?? ''),
                'worker_id' => $d['worker_id'] ?? null, 'attempts' => (int) ($d['attempts'] ?? 0),
                'error' => (string) ($d['error'] ?? ''), 'problem' => $c['problem'],
                'recommended_action' => $c['recommended_action'], 'created_at' => (int) ($d['created_at'] ?? $failedAt),
                'failed_at' => $failedAt, 'in_request' => $inRequest, 'notice' => self::notice($alert),
                'later_success' => $this->laterSuccess($clientId, (string) ($d['agent'] ?? ''),
                                                       (string) ($d['operation'] ?? ''), $failedAt)];
    }

    /** Whether the notice reached anyone: open (still being shown), delivered (the owner read it), acknowledged. */
    private static function notice(?array $a): array
    {
        if ($a === null) {
            return ['state' => 'not_raised', 'alert_id' => null, 'shown_count' => 0, 'last_shown_to' => null];
        }
        $state = $a['resolved_at'] === null ? 'open'
               : (strpos((string) $a['resolution'], 'delivered') === 0 ? 'delivered'
               : ((string) $a['resolution'] === 'acknowledged' ? 'acknowledged' : 'resolved'));
        return ['state' => $state, 'alert_id' => $a['id'], 'resolution' => $a['resolution'],
                'shown_count' => (int) $a['shown_count'], 'last_shown_to' => $a['last_shown_to'],
                'raised_at' => (int) $a['raised_at'], 'resolved_at' => $a['resolved_at'] === null ? null : (int) $a['resolved_at']];
    }

    private function alert(string $key): ?array
    {
        $stmt = $this->pdo->prepare('SELECT * FROM alerts WHERE dedupe_key = ? ORDER BY raised_at DESC LIMIT 1');
        $stmt->execute([$key]);
        return $stmt->fetch(PDO::FETCH_ASSOC) ?: null;
    }

    private function laterSuccess(string $clientId, string $agent, string $operation, int $after): ?array
    {
        if ($clientId === '' || $agent === '') {
            return null;
        }
        $stmt = $this->pdo->prepare('SELECT t.id, r.completed_at FROM tasks t JOIN task_results r ON r.task_id = t.id
                                     WHERE t.agent = ? AND t.operation = ? AND t.state = ? AND t.client_id = ?
                                       AND t.updated_at >= ? AND r.completed_at >= ? ORDER BY r.completed_at LIMIT 1');
        $stmt->execute([$agent, $operation, TaskState::SUCCEEDED, $clientId, $after, $after]);
        $row = $stmt->fetch(PDO::FETCH_ASSOC);
        return $row ? ['task_id' => $row['id'], 'completed_at' => (int) $row['completed_at']] : null;
    }

    private function label(string $clientId): string
    {
        if ($clientId === '') {
            return '';
        }
        $stmt = $this->pdo->prepare('SELECT label FROM api_tokens WHERE id = ?');
        $stmt->execute([$clientId]);
        $label = $stmt->fetchColumn();
        return $label === false ? $clientId : (string) $label;
    }
}
