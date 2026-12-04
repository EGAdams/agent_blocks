<?php
declare(strict_types=1);

namespace AgentBridge;

/**
 * Every queued or running task, with the lane it waits in, for the supervisor that watches the queues.
 *
 * `/worker/tasks/next` shows one task of one lane, so a task pinned to a machine whose worker is down was
 * invisible to it. This reads the same rows the queue watch reads. It claims nothing and carries no prompt.
 * An ordinary worker sees every lane; a pinned worker sees only its own workspaces.
 */
final class QueueInventory
{
    const LIMIT = 200;                          // SqliteWatchSource::active() stops there

    /** @var IWatchSource */ private $source;
    /** @var WorkerPins */   private $pins;

    public function __construct(IWatchSource $source, WorkerPins $pins)
    {
        $this->source = $source;
        $this->pins   = $pins;
    }

    public function read(Principal $who): array
    {
        $own    = $this->pins->workspacesFor($who);
        $pinned = $this->pins->pinned();
        $active = $this->source->active();
        $tasks  = [];
        foreach ($active as $t) {
            if ($own !== null && !in_array($t['workspace'], $own, true)) { continue; }
            $tasks[] = ['task_id' => $t['id'], 'state' => $t['state'], 'agent' => $t['agent'],
                        'operation' => $t['operation'], 'workspace' => $t['workspace'],
                        'lane' => in_array($t['workspace'], $pinned, true) ? $t['workspace'] : 'general',
                        'attempts' => (int) $t['attempts'], 'created_at' => (int) $t['created_at'],
                        'updated_at' => (int) $t['updated_at'],
                        'claimed_at' => isset($t['claimed_at']) ? (int) $t['claimed_at'] : null];
        }
        return ['complete' => $own === null && count($active) < self::LIMIT,
                'lanes' => array_merge($own === null ? ['general'] : [], $own ?? $pinned), 'tasks' => $tasks];
    }
}
