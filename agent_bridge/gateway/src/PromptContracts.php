<?php
declare(strict_types=1);

namespace AgentBridge;

/**
 * The prompt shape each structured agent accepts, checked before a task is queued.
 *
 * The Notes and Machine Supervisor workers (and the other JSON agents) refuse a natural-language prompt, but
 * only after a worker has claimed it -- minutes later, on another machine, as a failed task. The same rule here
 * refuses it in the submit reply instead: nothing is queued, so nothing runs and nothing can run twice, and the
 * idempotency_key is not stored, so the corrected prompt may reuse it. The contracts are data (config
 * `prompt_contracts`, agent => ['key' => <the JSON key naming the operation>, 'example' => <a valid prompt>]);
 * an agent with no entry is not checked. Only the shape every one of those workers checks first is checked here
 * (a JSON object with a string under its key) -- never more, so nothing a worker would take is refused here; each
 * worker still validates the rest.
 */
final class PromptContracts
{
    /** @var array<string,array{key:string,example:string}> */ private $contracts;

    public function __construct(array $contracts)
    {
        $this->contracts = [];
        foreach ($contracts as $agent => $c) {
            if (is_array($c) && isset($c['key']) && is_string($c['key']) && $c['key'] !== '') {
                $this->contracts[(string) $agent] = ['key' => $c['key'], 'example' => (string) ($c['example'] ?? '')];
            }
        }
    }

    /** The workers' own refusal texts, as of 2026-12-09 (lancedb_memory/agent_bridge_worker/*_agent.py). */
    public static function defaults(): array
    {
        return [
            'notes'              => ['key' => 'notes', 'example' => '{"notes": "list"}'],
            'machine-supervisor' => ['key' => 'supervisor', 'example' => '{"supervisor": "status", "machine": "SQMC"}'],
            'deploy'             => ['key' => 'deploy', 'example' => '{"deploy": "status", "project": "dashboard"}'],
            'browser'            => ['key' => 'browser', 'example' => '{"browser": "open", "url": "https://example.com"}'],
            'chatgpt-relay'      => ['key' => 'relay', 'example' => '{"relay": "ask", "message": "..."}'],
            'cashy-r46'          => ['key' => 'cashy', 'example' => '{"cashy": "status", "machine": "R46", "session": "r46-bridge"}'],
            'scala-storage'      => ['key' => 'storage', 'example' => '{"storage": "folders", "machine": "BATI"}'],
            'android-photos'     => ['key' => 'android', 'example' => '{"android": "list_recent_photos", "count": 15}'],
            'bati-desktop'       => ['key' => 'bati', 'example' => '{"bati": "status", "machine": "BATI"}'],
            'failure-triage'     => ['key' => 'triage', 'example' => '{"triage": "status"}'],
            'agent-improvement'  => ['key' => 'improvement', 'example' => '{"improvement": "status", "cycle_id": "..."}'],
        ];
    }

    /** What is wrong with the envelope's prompt for its agent, or null when it fits (or the agent has no contract). */
    public function problem(array $body): ?string
    {
        $agent = isset($body['agent']) && is_string($body['agent']) ? $body['agent'] : '';
        if (!isset($this->contracts[$agent])) {
            return null;
        }
        $c      = $this->contracts[$agent];
        $prompt = isset($body['prompt']) && is_string($body['prompt']) ? $body['prompt'] : '';
        $parsed = json_decode($prompt, true);
        if (!is_array($parsed) || ($parsed !== [] && array_keys($parsed) === range(0, count($parsed) - 1))) {
            $found = 'it is ' . (trim($prompt) === '' ? 'empty' : (is_array($parsed) ? 'a JSON array' : 'not a JSON object'));
        } elseif (!isset($parsed[$c['key']]) || !is_string($parsed[$c['key']])) {
            $found = 'its JSON has no string "' . $c['key'] . '" key';
        } else {
            return null;
        }
        return 'the ' . $agent . ' agent takes a JSON object whose "' . $c['key'] . '" key names the operation'
             . ($c['example'] !== '' ? ', e.g. ' . $c['example'] : '') . '; this prompt does not fit: ' . $found
             . '. Nothing was queued and nothing ran: correct the prompt to that shape and submit it once '
             . '(the same idempotency_key may be reused, because nothing was stored).';
    }
}

/** Told when a submit is refused by a prompt contract, so the refusal is on record for the failure lessons. */
interface IContractRecorder
{
    public function contractRefused(Principal $who, array $body, string $problem): void;
}

final class CheckPromptContractPhase implements ISubmitPhase
{
    /** @var PromptContracts */        private $contracts;
    /** @var IContractRecorder|null */ private $recorder;

    public function __construct(PromptContracts $contracts, ?IContractRecorder $recorder = null)
    {
        $this->contracts = $contracts;
        $this->recorder  = $recorder;
    }

    public function name(): string { return 'CheckPromptContract'; }

    public function run(SubmitContext $context): void
    {
        $problem = $this->contracts->problem((array) $context->body);
        if ($problem === null) {
            return;
        }
        if ($this->recorder !== null && $context->principal !== null) {
            $this->recorder->contractRefused($context->principal, (array) $context->body, $problem);
        }
        throw new BridgeError(422, 'prompt_contract', $problem);
    }
}
