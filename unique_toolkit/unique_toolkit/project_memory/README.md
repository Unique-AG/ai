# `project_memory` — read a project's memory

A project's memory is built nightly from its owner's project chats and stored
by the platform (`/projects/{projectId}/memory`). Chats read the `document`
into their context. This package reads it; it never writes.

Only the project's owner can read it, so construct the service for the user
who owns the project. A project that does not exist, or that belongs to
someone else, raises the SDK's not-found error; with Projects off for the
user, the endpoint answers 403.

## Usage

```python
from unique_toolkit.project_memory import ProjectMemories

# Preferred: from a UniqueContext plus the project id
memories = ProjectMemories.from_context(context, project_id="custom_space_...")

# Or from settings, or straight from a project chat event
memories = ProjectMemories.from_settings(settings, project_id="custom_space_...")
memories = ProjectMemories.from_event(event)  # uses event.payload.project_id

memory = await memories.get_async()  # or memories.get()
if memory.document:
    ...
```

`get` / `get_async` return a typed `ProjectMemory` (`id`, `project_id`,
`document`, `created_at`, `updated_at`). Every field is `None` until the
nightly job first writes the memory. The job's private `state` is not exposed.

All three ids (`user_id`, `company_id`, `project_id`) must be non-empty
strings; the constructor raises `ValueError` otherwise, so `from_event` on a
chat outside a project raises.
