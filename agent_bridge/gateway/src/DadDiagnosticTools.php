<?php
declare(strict_types=1);
namespace AgentBridge;

require_once __DIR__ . '/AgentTaskTools.php';

final class DadDiagnosticTools extends AgentTaskTools
{
    const NAME = 'dad_terminal_diagnostic';
    const COMMANDS = ['df -h', 'free -h', 'uptime', 'lsblk', 'systemctl --failed', 'ip -br addr'];

    protected function agent(): string { return 'dad-computer'; }
    protected function workspace(): string { return 'dad-computer'; }
    protected function tools(): array { return [self::NAME => ['diagnostic', 'inspect', ['command'], ['command']]]; }
    protected function detailKeys(): array
    {
        return ['command', 'output', 'exit_status', 'error', 'tty_bytes', 'first_output_ms', 'total_ms',
                'lifecycle', 'pid', 'elapsed_ms', 'last_progress_at', 'last_output_at'];
    }

    protected function requestFor(string $op, array $args, array $allowed, array $required): array
    {
        if (array_keys($args) !== ['command'] || !in_array($args['command'], self::COMMANDS, true)) {
            throw new BridgeError(422, 'invalid_command', 'Choose exactly one listed diagnostic.');
        }
        return ['computer' => $op, 'machine' => 'DAD', 'command' => $args['command']];
    }

    protected function definitionTable(): array
    {
        return [self::NAME => [
            'title' => 'Run a diagnostic on Dad’s computer',
            'description' => 'Runs a fixed diagnostic without Codex. Uses dad-terminal on tty2 when visible. '
                . 'verified refers to command success only. tty_bytes reports write acceptance, never screen readback.',
            'inputSchema' => ['type' => 'object', 'additionalProperties' => false, 'required' => ['command'],
                              'properties' => ['command' => ['type' => 'string', 'enum' => self::COMMANDS]]],
            'annotations' => ['readOnlyHint' => false, 'openWorldHint' => false],
        ]];
    }

    protected function pending(): string { return 'Dispatch acknowledged. Follow get_agent_task_status and get_agent_task_result with task_id. Do not resubmit.'; }
    protected function notDone(array $details): string { return 'Check exit_status, error and tty_bytes.'; }
}
