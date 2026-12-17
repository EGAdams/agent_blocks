<?php
/**
 * The gateway's interfaces. Every concrete class is named only in
 * Bootstrap.php (the composition root); everything else talks to these.
 *
 * Written for PHP 7.4 syntax on purpose: the website's main PHP is 7.4, and
 * the subdomain this is meant for runs 8.3. No enums, readonly, match,
 * union types, nullsafe operator or named arguments.
 */
declare(strict_types=1);

namespace AgentBridge;

interface IClock
{
    public function now(): int;
}

interface IIdGenerator
{
    public function newId(string $prefix): string;
    public function newSecret(): string;
}

/** Who is calling. Returns null when the credential is missing or wrong. */
interface ITaskAuthenticator
{
    public function authenticate(Request $request): ?Principal;
}

/** Shape-only checks on a submitted envelope. Returns a list of problems. */
interface ITaskValidator
{
    /** @return string[] */
    public function validate(array $body): array;
}

/** Server-side policy. The requested approval_mode is an input, never the answer. */
interface ITaskAuthorizer
{
    public function authorize(Principal $principal, array $envelope): Decision;
}

/** Account visibility Strategy, shared by REST, MCP families and alert notices. */
interface IRecordVisibility
{
    public function allows(Principal $who): bool;
    public function shared(Principal $who): bool;
    public function visible(Principal $who, array $alert): bool;
    public function snapshot(Principal $who, array $snapshot): array;
    public function requireAlert(Principal $who, ?array $alert): void;
}

/** What clients may read and write about tasks. */
interface ITaskRepository
{
    public function insert(array $task): array;
    public function findByIdempotency(string $clientId, string $key): ?array;
    public function find(string $id): ?array;
    /** @return array[] */
    public function events(string $id, int $afterSeq): array;
    public function appendEvent(string $id, string $kind, string $message): void;
    public function result(string $id): ?array;
    /** Returns the task after the request, or null if there is no such task. */
    public function requestCancel(string $id): ?array;
}

/** What workers may do: claim with a lease, keep it alive, and finish. */
interface ITaskLeaseManager
{
    /**
     * The oldest queued task. `$skip` is a lane filter: each entry is `operation@workspace`, and a task matching
     * one is passed over (never claimed, never changed), so a reserved worker is not stuck behind a long task
     * it will not run. Order among the rest is unchanged: created_at, then id.
     * `$only` (when not null) and `$exclude` are workspace lists: worker pins (WorkerPins), so a workspace
     * pinned to one machine's worker is offered to that worker alone.
     * @param string[] $skip
     */
    public function next(array $skip = [], ?array $only = null, array $exclude = []): ?array;
    public function claim(string $id, string $workerId, int $leaseSeconds): ?array;
    public function claimNext(array $workspaces, string $workerId, int $leaseSeconds, string $token): ?array;
    public function heartbeat(string $id, string $leaseToken, int $leaseSeconds, bool $confirm = false): ?array;
    public function complete(string $id, string $leaseToken, array $result): bool;
    /** Returns the state the task ended in, or null if the lease was not valid. */
    public function fail(string $id, string $leaseToken, string $reason, bool $retryable, bool $cancelled): ?string;
    /** Expired leases go back to queued, or to failed once attempts run out. */
    public function recoverExpired(): int;
}

interface IAgentRegistry
{
    /** @return array[] */
    public function enabledAgents(): array;
    public function agent(string $name): ?array;
}

interface IAuditLogger
{
    public function record(string $actor, string $action, ?string $taskId, string $outcome, array $detail = []): void;
}

/**
 * Content-addressed bytes (scan pages, originals). Found only by a sha256 the
 * server checked on the way in, and checked again on the way out.
 */
interface IBlobStore
{
    /** Stores $bytes under $sha256 after checking they hash to it. Idempotent. */
    public function put(string $sha256, string $bytes): void;
    public function has(string $sha256): bool;
    /** The bytes, or BridgeError when missing or no longer matching their hash. */
    public function read(string $sha256): string;
}

/**
 * A PDF on its way from a client to an attachment: begun with its declared size and sha256, filled in order, then
 * finished (checked whole and moved into the blob store). Each upload belongs to the client that began it.
 */
interface IUploadStore
{
    /** A new open upload; returns its row. */
    public function begin(string $clientId, string $name, int $bytes, string $sha256): array;
    public function find(string $uploadId): ?array;
    /** Appends $data at $offset (a repeat of bytes already received is accepted); returns the row. */
    public function append(string $uploadId, int $offset, string $data): array;
    /** The bytes received so far, from staging. */
    public function staged(string $uploadId): string;
    /** Marks an upload ready (its bytes are in the blob store) and drops its staging file. */
    public function markReady(string $uploadId, int $pages): array;
    public function openCount(string $clientId): int;
    /** Forgets open uploads older than $seconds; returns how many. */
    public function sweep(int $seconds): int;
}

/** Fetches one public https URL's bytes, at most $maxBytes, for an upload made from a link. */
interface IUrlFetcher
{
    /** @return array{0:string,1:string} [bytes, final host]; throws BridgeError when refused or failed */
    public function fetch(string $url, int $maxBytes): array;
}

/**
 * A family of named MCP tools McpEndpoint lists and dispatches without knowing what they do: AgentTaskTools'
 * subclasses (notes_*) and UploadTools (notes_upload_*).
 */
interface IToolFamily
{
    public function handles(string $name): bool;
    public function offered(Principal $who): bool;
    /** @return array[] tool definitions this caller may see */
    public function definitions(Principal $who): array;
    public function call(Request $r, Principal $who, string $name, array $args): array;
    /** The sentences the MCP initialize instructions carry when these tools are offered. */
    public function instructions(): string;
}

/** Files a browser.download task saved, published by the worker for viewing. */
interface IDownloadStore
{
    /** Replaces every file of $taskId with $files (each carrying its own 'pages'), in one transaction. */
    public function saveTask(string $taskId, array $files): void;
    public function find(string $fileId): ?array;
    /** @return array[] the task's files in order, without their text */
    public function byTask(string $taskId): array;
    /** @return array[] newest first, without their text */
    public function recent(string $clientId, int $limit): array;
    /** @return array[] every rendition of every page */
    public function pages(string $fileId): array;
    public function page(string $fileId, int $page, string $rendition): ?array;
}

/** Scan records uploaded by the worker, each bound to the scan task that made it. */
interface IScanStore
{
    /** Upserts one scan with its pages and texts, in one transaction. */
    public function save(array $scan, array $pages, array $texts): void;
    public function find(string $scanId): ?array;
    public function findByTask(string $taskId): ?array;
    /** Newest first; $before is a scan_id cursor from a previous page. */
    public function recent(string $clientId, int $limit, ?string $before): array;
    /** @return array[] every rendition of every page */
    public function pages(string $scanId): array;
    public function page(string $scanId, int $page, string $rendition): ?array;
    /** @return array[] */
    public function texts(string $scanId, ?int $page): array;
    /** The queued or running scan task for this exact prompt (one per scanner), if any. */
    public function activeStart(string $prompt): ?array;
    public function startsSince(string $clientId, int $since): int;
}

/** One visible step of the submission workflow. Throws BridgeError to stop. */
interface ISubmitPhase
{
    public function name(): string;
    public function run(SubmitContext $context): void;
}

final class Principal
{
    /** @var string */ public $id;
    /** @var string */ public $role;
    /** @var string */ public $label;

    public function __construct(string $id, string $role, string $label)
    {
        $this->id    = $id;
        $this->role  = $role;
        $this->label = $label;
    }
}

final class Decision
{
    /** @var bool */   public $allowed;
    /** @var string */ public $reason;
    /** @var string */ public $effectiveApprovalMode;

    public function __construct(bool $allowed, string $reason, string $effectiveApprovalMode)
    {
        $this->allowed               = $allowed;
        $this->reason                = $reason;
        $this->effectiveApprovalMode = $effectiveApprovalMode;
    }
}

final class BridgeError extends \RuntimeException
{
    /** @var int */    public $status;
    /** @var string */ public $errorCode;

    public function __construct(int $status, string $errorCode, string $message)
    {
        parent::__construct($message);
        $this->status    = $status;
        $this->errorCode = $errorCode;
    }
}

/** State carried through the submit phases. Owned by SubmitWorkflow. */
final class SubmitContext
{
    /** @var Request */        public $request;
    /** @var array|null */     public $body = null;
    /** @var Principal|null */ public $principal = null;
    /** @var Decision|null */  public $decision = null;
    /** @var array|null */     public $task = null;
    /** @var bool */           public $replayed = false;
    /** @var string[] */       public $phasesRun = [];
    /** @var array|null the request row the submitter named, once ResolveRequest has checked it */
    public $declaredRequest = null;
    /** @var string|null the request the task was linked to, set by LinkRequest */
    public $requestId = null;
    /** @var string|null how it got there: 'declared' (its submitter named it) or 'adopted' */
    public $requestLink = null;

    public function __construct(Request $request)
    {
        $this->request = $request;
    }
}
