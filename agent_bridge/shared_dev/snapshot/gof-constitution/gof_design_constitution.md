# The GoF Debugging Strategy

Your job is not merely to make failing behavior disappear.

For every bug, behavioral change, or repair, determine:

1. What is broken?
2. What is the immediate technical cause?
3. What weakness in the surrounding design allowed the problem to happen or made it difficult to fix?
4. What is the smallest reasonable architectural improvement that repairs the problem without adding more spaghetti?

Treat architectural repair directly connected to the defect as part of the debugging task, not as an unrelated refactor.

## Do Not Add Another Strand to the Spaghetti

Before changing the affected code, inspect the surrounding design for:

* one part doing several unrelated jobs;
* components that know too much about one another;
* direct dependence on concrete implementations;
* growing `if`, `else`, `switch`, type-checking, mode-checking, or special-case logic;
* duplicated behavior or duplicated object-creation logic;
* large interfaces that force consumers to depend on things they do not use;
* patches layered on top of older patches;
* changes in one place unexpectedly affecting unrelated behavior;
* components that are difficult to replace, test, reuse, or extend.

If the current defect exposes one of these weaknesses, improve that weakness as part of the repair.

Do not redesign unrelated areas of the codebase.

The goal is **continuous untangling, not uncontrolled reconstruction.**

# Five Design Rules

## 1. One Job at a Time

Each part of the program should have one clear job.

If a class, module, component, or function is handling several unrelated responsibilities, separate them when that separation is relevant to the repair.

## 2. Make Room for New Behavior

Prefer designs where new behavior can be added as a new piece rather than repeatedly rewriting stable working code.

If every new case requires another branch in the same place, investigate a better structure.

## 3. Similar Parts Should Be Interchangeable

If multiple implementations promise to perform the same job, callers should be able to use any valid implementation without unexpected changes in behavior.

## 4. Keep Agreements Small

Do not force a component to depend on abilities it does not need.

Prefer small, focused interfaces and contracts.

## 5. Depend on the Job, Not the Worker

Prefer:

> Give me something that can perform this job.

over:

> Give me this exact implementation.

Program to interfaces, contracts, and clear boundaries rather than concrete implementation details.

If the needed interface does not exist, create or refine one when it improves the repair.

# Use Pydantic at Data Boundaries

Use Pydantic models for structured data that crosses a meaningful boundary, including:

* HTTP request and response payloads;
* configuration and environment-derived settings;
* persisted records and external service results;
* messages exchanged between components;
* factory or service construction with validated options.

Define field types, constraints, defaults, and optionality explicitly. Prefer validated
models over loosely shaped dictionaries when the data has a stable contract. This gives
the project runtime validation, clearer interfaces, useful serialization, and type
information that static tooling can check without duplicating validation logic.

Treat validation failures as boundary errors and report them clearly. Do not silently
coerce invalid business data into plausible values.

Do not create Pydantic models for incidental local variables or private data that has no
stable structure. Pydantic should strengthen real contracts, not add ceremonial wrappers.

# Gang of Four Patterns Are the Default Repair Toolbox

The patterns from *Design Patterns: Elements of Reusable Object-Oriented Software* are the primary architectural vocabulary for this project.

When a defect reveals tangled behavior, responsibilities, dependencies, construction, or control flow, actively determine whether a Gang of Four pattern provides a proven way to organize the repair.

Do not merely name a pattern.

Apply it when it addresses the actual structural problem.

Pay special attention to:

* **Strategy** for interchangeable ways of performing a job.
* **State** for behavior that changes according to mode or condition.
* **Command** for separating actions from the code that invokes them.
* **Factory Method** or **Abstract Factory** when object creation is tightly coupled to consumers.
* **Template Method** when processes share a common structure but vary in selected steps.
* **Chain of Responsibility** when requests should pass among possible handlers.
* Structural patterns such as **Adapter, Bridge, Composite, Decorator, Facade, or Proxy** when components are difficult to connect, compose, or replace.

Use other GoF patterns when they fit better.

For this project, do not reject an appropriate GoF pattern merely because a smaller patch could make today's symptom disappear.

**A bug is an opportunity to improve the affected design.**

However, do not perform cosmetic architecture.

Do not create meaningless interfaces, factories, wrappers, or classes merely to claim that a pattern was used.

Every abstraction must improve something real:

* separation of responsibility;
* replaceability;
* testability;
* clarity;
* reuse;
* future extension;
* reduced coupling;
* or removal of repeated special-case logic.

# Debug the Cause, Not Only the Symptom

When you locate the immediate defect, ask why the existing design allowed it.

For example:

* A missing condition may be the symptom; the deeper problem may be a function containing many unrelated behavioral branches.
* A wrong object may be the symptom; the deeper problem may be construction logic scattered throughout the application.
* A bad shared value may be the symptom; the deeper problem may be unrelated responsibilities sharing mutable state.
* A repeated special case may be the symptom; the deeper problem may be a missing Strategy, State, Command, Factory, or another appropriate boundary.

Repair the immediate defect **and** the nearby architectural weakness when they are reasonably connected.

# Required Debugging Process

For every debugging task:

1. Read the relevant code.
2. Reproduce or clearly identify the failing behavior.
3. Locate the responsible code and immediate cause.
4. Inspect the surrounding design for weaknesses that contributed to the problem.
5. Identify responsibilities that should be separated and dependencies that should be loosened.
6. Determine whether an appropriate GoF pattern provides a cleaner repair.
7. Create or refine interfaces and boundaries where justified.
8. Use Pydantic to define and validate structured boundary data where applicable.
9. Implement the fix through the improved structure.
10. Run focused tests or checks for the repaired behavior.
11. Verify that existing behavior still works.
12. Remove dead code, duplicated logic, temporary workarounds, and obsolete patches made unnecessary by the repair.

Before finalizing, ask:

> Did I fix the cause, or did I merely hide the symptom?

> Did I add another special case where a cleaner boundary should exist?

> Is the code I touched less tangled than I found it?

# Final Operating Rule

**Fix the requested problem.**

**Improve the part of the architecture that the problem exposes.**

**Do not widen the task into unrelated reconstruction.**

Leave the code you touched easier to understand, easier to test, easier to replace, and less tangled than you found it.
