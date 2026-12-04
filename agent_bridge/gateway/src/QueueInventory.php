<?php
declare(strict_types=1);

namespace AgentBridge;

/**
 * Every queued or running task, with the lane it waits in, for the supervisor that watches the queues.
 *
 * `/worker/tasks/next` shows one task of one lane, so a task pinned to a machine whose worker is down was
 * invisible to it. This reads the same rows the queue watch reads. It claims nothing and carries no prompt.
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

    public function read(): array
    {
        $pinned = $this->pins->pinned();
        $active = $this->source->active();
        return ['complete' => count($active) < self::LIMIT, 'lanes' => array_merge(['general'], $pinned),
                'tasks' => array_map(function ($t) use ($pinned) {
                    return ['task_id' => $t['id'], 'state' => $t['state'], 'agent' => $t['agent'],
                            'operation' => $t['operation'], 'workspace' => $t['workspace'],
                            'lane' => in_array($t['workspace'], $pinned, true) ? $t['workspace'] : 'general',
                            'attempts' => (int) $t['attempts'], 'created_at' => (int) $t['created_at'],
                            'updated_at' => (int) $t['updated_at'],
                            'claimed_at' => isset($t['claimed_at']) ? (int) $t['claimed_at'] : null];
                }, $active)];
    }
}
