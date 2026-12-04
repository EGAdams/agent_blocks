<?php
declare(strict_types=1);
namespace AgentBridge\Tests;

/** A gateway with the r46-terminal agent, somewhere to keep blobs. */
function r46World(): World
{
    return new World([
        'allowed_operations' => ['inspect', 'implement'],
        'allowed_modes'      => ['read_only', 'workspace_write'],
        'scans_dir'          => scanDir(),
        'agents' => [
            ['name' => 'r46-terminal', 'display_name' => 'R46 Terminal', 'description' => 'Mom\'s PC',
             'operations' => ['inspect', 'implement'], 'workspaces' => ['r46-terminal'], 'write_workspaces' => ['r46-terminal']],
        ],
    ]);
}

function r46Task(World $w, array $prompt): array
{
    $r = $w->submit(['agent' => 'r46-terminal', 'workspace' => 'r46-terminal', 'operation' => 'inspect',
                     'prompt' => json_encode($prompt)]);
    eq(201, $r->status, 'submitted');
    $id = $r->json['task_id'];
    list(, $lease) = claimTask($w, $id);
    return [$id, $lease];
}

function screenManifest(World $w, string $id, string $lease): array
{
    $jpeg = "\xff\xd8\xff R46 desktop";
    $sha  = putBlob($w, $id, $jpeg);
    return ['task_id' => $id, 'lease_token' => $lease, 'files' => [[
        'idx' => 0, 'name' => 'r46-screen-1.jpg', 'original_name' => 'r46-screen-1.jpg', 'saved_path' => '',
        'mime' => 'image/jpeg', 'bytes' => strlen($jpeg), 'sha256' => $sha, 'original_stored' => true, 'kind' => 'image',
        'page_count' => 1, 'text' => '', 'text_truncated' => false, 'note' => 'R46 desktop screenshot',
        'pages' => [['page' => 1, 'rendition' => 'full', 'mime' => 'image/jpeg', 'width' => 1920, 'height' => 1080,
                     'bytes' => strlen($jpeg), 'sha256' => $sha]]]]];
}

test('r46: a desktop screenshot is published for viewing', function () {
    $w = r46World();
    list($id, $lease) = r46Task($w, ['machine' => 'R46', 'terminal' => 'desktop', 'desktop' => 'screenshot']);
    $r = $w->call('POST', "/worker/downloads/$id", $w->worker, screenManifest($w, $id, $lease));
    eq(200, $r->status, 'manifest');
    ok($r->json['files'][0]['file_id'] !== '', 'file id given');
});

test('r46: no other terminal action can publish a file', function () {
    $w = r46World();
    list($id, $lease) = r46Task($w, ['machine' => 'R46', 'terminal' => 'send', 'command' => 'pwd']);
    eq(404, $w->call('POST', "/worker/downloads/$id/blobs/" . hash('sha256', 'x'), $w->worker, 'x')->status, 'send');
    list($id, $lease) = r46Task($w, ['machine' => 'R46', 'terminal' => 'desktop', 'desktop' => 'windows']);
    eq(404, $w->call('POST', "/worker/downloads/$id/blobs/" . hash('sha256', 'x'), $w->worker, 'x')->status, 'windows');
});
