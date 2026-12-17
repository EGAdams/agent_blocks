<?php
declare(strict_types=1);
namespace AgentBridge;

require_once __DIR__ . '/AgentTaskTools.php';

final class LadyCashTools extends AgentTaskTools
{
    const NAME = 'lady_cash_control';
    const COMMANDS = ['status', 'blank', 'home', 'current-note', 'up', 'down', 'zoom-in',
                      'zoom-out', 'zoom-reset', 'approved', 'smaller', 'compact'];

    protected function agent(): string { return 'lady-cash'; }
    protected function workspace(): string { return 'lady-cash'; }
    protected function tools(): array { return [self::NAME => ['control', 'implement', ['command'], ['command']]]; }
    protected function detailKeys(): array
    {
        return ['command', 'accepted', 'scale', 'rect', 'error', 'lifecycle'];
    }

    protected function requestFor(string $op, array $args, array $allowed, array $required): array
    {
        if (array_keys($args) !== ['command'] || !in_array($args['command'], self::COMMANDS, true)) {
            throw new BridgeError(422, 'invalid_command', 'Choose exactly one listed browser control.');
        }
        return $args;
    }

    protected function definitionTable(): array
    {
        return [self::NAME => [
            'title' => 'Control Lady Cash',
            'description' => 'Control the dedicated Chrome window on Dad’s computer. Only on explicit request. '
                . 'home opens Dad Home. approved restores 584x446. smaller and compact shrink the window. '
                . 'Scroll and navigation report command acceptance only. No Codex.',
            'inputSchema' => ['type' => 'object', 'additionalProperties' => false, 'required' => ['command'],
                              'properties' => ['command' => ['type' => 'string', 'enum' => self::COMMANDS]]],
            'annotations' => ['readOnlyHint' => false, 'openWorldHint' => false],
        ]];
    }

    protected function pending(): string { return 'Dispatch acknowledged. Follow get_agent_task_status and get_agent_task_result with task_id. Do not resubmit.'; }
    protected function notDone(array $details): string { return 'Check accepted, error and lifecycle.'; }
}
