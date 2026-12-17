<?php
declare(strict_types=1);

// Opt-in only. Derive the principal and worker from Dad's existing private email route.
return static function (array $config): array {
    $route = $config['private_agent_routes']['dad-email'] ?? [];
    $id = $route['client_id'] ?? '';
    $pins = array_keys(array_filter($config['worker_pins'] ?? [], static function ($names) {
        return in_array('dad-email', $names, true);
    }));
    if (!$id || ($route['sender'] ?? '') !== 'dad-chatgpt-bridge' || count($pins) !== 1
        || !isset($config['client_scopes'][$id])) {
        throw new RuntimeException('Verify Dad’s private client and unique machine pin before enabling Shiori.');
    }
    if (isset($config['private_agent_routes']['shiori']) || in_array('shiori', array_column($config['agents'], 'name'), true)) {
        throw new RuntimeException('Shiori already configured. Review the existing route.');
    }
    foreach ($config['worker_pins'] as $names) {
        if (in_array('shiori', $names, true)) {
            throw new RuntimeException('Review existing Shiori worker pin.');
        }
    }
    $config['agents'][] = [
        'name' => 'shiori', 'display_name' => 'Shiori', 'description' => 'Find notes or open a saved study on Dad’s computer.',
        'operations' => ['inspect'], 'workspaces' => ['shiori'], 'write_workspaces' => [],
    ];
    $config['private_agent_routes']['shiori'] = ['client_id' => $id, 'sender' => 'dad-chatgpt-bridge'];
    $config['protected_agents'][] = 'shiori';
    $config['protected_workspaces'][] = 'shiori';
    foreach (['agents', 'workspaces'] as $field) {
        if (isset($config['client_scopes'][$id][$field])) {
            $config['client_scopes'][$id][$field][] = 'shiori';
        }
    }
    $config['worker_pins'][$pins[0]][] = 'shiori';
    return $config;
};
