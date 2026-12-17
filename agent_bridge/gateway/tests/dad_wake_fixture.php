<?php
declare(strict_types=1);

// Isolated HTTP + WebSocket integration fixture. The argument is an empty temporary test directory.
if (PHP_SAPI !== 'cli' || count($argv) !== 2) {
    exit(1);
}
require_once __DIR__ . '/../src/Bootstrap.php';

use AgentBridge\Bootstrap;
use AgentBridge\Database;
use AgentBridge\RandomIds;
use AgentBridge\SystemClock;
use AgentBridge\TokenAuthenticator;

$dir = $argv[1];
$config = [
    'database' => $dir . '/fixture.sqlite',
    'lease_seconds' => 30,
    'agents' => [
        ['name' => 'dad-codex', 'display_name' => 'Dad Codex', 'description' => 'Synthetic task',
         'operations' => ['inspect'], 'workspaces' => ['dad-codex']],
        ['name' => 'dad-saver', 'display_name' => 'Dad Saver', 'description' => 'Synthetic second lane task',
         'operations' => ['inspect'], 'workspaces' => ['dad-saver']],
    ],
];
$pdo = Database::open($config['database']);
Bootstrap::migrate($pdo, $config, __DIR__ . '/../migrations');
$tokens = [];
foreach (['client' => 'client', 'dad' => 'worker', 'other' => 'worker'] as $name => $role) {
    $tokens[$name] = TokenAuthenticator::issue($pdo, new RandomIds(), new SystemClock(), $role, $name);
}
$config['worker_pins'] = [$tokens['dad']['id'] => ['dad-codex', 'dad-saver']];
file_put_contents($dir . '/bridge.php', '<?php return ' . var_export($config, true) . ';', LOCK_EX);
echo json_encode(array_column($tokens, 'token', null));
