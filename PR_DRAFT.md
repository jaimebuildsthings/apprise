## Description
**Related issue (if applicable):** none

Adds a native plugin for [Blipr](https://blipr.dev), a push notification service for iPhone. You publish a message to a topic over HTTP and it arrives on every iPhone subscribed to that topic. The hosted service runs at blipr.dev and the server can also be self-hosted, so the plugin supports both, the same way the ntfy plugin does.

## Blipr Notifications
* **Source**: https://blipr.dev
* **Image Support**: No
* **Message Format**: Plain Text / Markdown
* **Message Limit**: 32768 characters (Apprise default; no server-side limit)

Blipr delivers messages from scripts, CI, servers and AI agents to an iPhone app. Topics are either public (`my-topic`) or protected and owned by a handle (`@handle/my-topic`). A public topic is open to anyone who knows its name; a protected topic needs a token. Priorities run from 1 (quiet, no banner) to 5 (Time-Sensitive, breaks through Focus).

## Account Setup
1. Install Blipr from the App Store and subscribe to a topic. Subscribing creates the topic.
2. Optional: sign in and create a token in the app. An account token lets you publish to public topics on your account limits; a topic token is required to publish to a protected `@handle/topic`.
3. Publish using the topic name (and token, if you have one).

## Syntax

Valid syntax is as follows:
- `blipr://{topic}`
- `blipr://{topic1}/{topic2}/{topicN}`
- `blipr://{token}@{topic}`
- `blipr://{token}@blipr.dev/@{handle}/{topic}`
- `blipr://{host}/{topic}`
- `blipr://{host}:{port}/{topic}`
- `bliprs://{token}@{host}/{topic1}/{topicN}`
- `bliprs://{token}@{host}/@{handle}/{topic}`

`blipr://` with no host talks to the hosted service over HTTPS. When the first part of the URL is a hostname (it contains a period, a port, an IP address, or is `localhost`) the plugin talks to that self-hosted server: `blipr://` uses HTTP and `bliprs://` uses HTTPS. Topic names can never contain a period, so this is unambiguous. A single label hostname on a private network can be forced with `?mode=private`.

A protected topic is written as `@handle/topic` in the path. Since a bare `@` right after `://` reads as userinfo, the hosted form names `blipr.dev` as the host first: `blipr://{token}@blipr.dev/@handle/topic`. `%40handle` is accepted in place of `@handle`, and `?to=@handle/topic` works too. Topic URLs copied from the browser (`https://blipr.dev/blip/my-topic`) are also recognized.

## Parameter Breakdown

| Variable | Required | Description |
|----------|----------|-------------|
| topic    | Yes      | One or more topics. Public topics are 1 to 64 of `A-Z a-z 0-9 _ -`. Protected topics are `@handle/topic`. |
| token    | No       | A `blipr_pk_...` token, sent as `Authorization: Bearer`. An account token for public topics, or a topic token for a protected topic. Also accepted as `?token=`. |
| host     | No       | A self-hosted Blipr server. Defaults to the hosted service at blipr.dev. |
| port     | No       | The port of a self-hosted server. |
| priority | No       | `1`/`min`, `2`/`low`, `3`/`default`, `4`/`high`, `5`/`max`. When it is not set, the priority follows the Apprise notification type: `info` and `success` send 3, `warning` and `failure` send 4. Level 5 is never chosen automatically. |
| tags     | No       | Comma separated tags or emoji shortcodes, for example `warning,disk`. `xtags` is the canonical name so it never collides with Apprise's own tags in a config file. |
| click    | No       | A URL opened when the notification is tapped. |
| mode     | No       | `cloud` or `private`. Detected from the URL; only needed for a single label hostname. |
| to       | No       | Additional topics, handy in YAML configuration. |

Setting `format=markdown` turns on Blipr's Markdown rendering for the message.

## Examples

Send a simple message to a public topic:
```bash
apprise -vv -t "Title" -b "Message content" \
    blipr://my-topic
```

Send to a protected topic with its token at high priority:
```bash
apprise -vv -t "Build finished" -b "All tests passed" \
    "blipr://blipr_pk_abc123@blipr.dev/@myhandle/builds?priority=high"
```

Send to a self-hosted server over HTTPS:
```bash
apprise -vv -b "Message content" \
    bliprs://blipr.example.com/my-topic
```

## New Service Completion Status
* [x] apprise/plugins/blipr.py
* [x] pyproject.toml
    - Update keywords section to identify the new service (alphabetically).
* [x] README.md
    - Add entry for the new service (quick reference only).
* [x] packaging/redhat/python-apprise.spec
    - add new service into the `%global common_description`

## Checklist
* [ ] Documentation ticket created (if applicable): [apprise-docs/##](https://github.com/caronc/apprise-docs/pull/)
* [x] The change is tested and works locally.
* [x] No commented-out code in this PR.
* [x] No lint errors (use `tox -e lint` and optionally `tox -e format`).
* [x] Test coverage added or updated (use `tox -e qa`).

Notes for review:
- The plugin sends the publish as JSON (`message`, `title`, `priority`, `tags`, `click`, `markdown`) rather than a text body plus `X-` headers, so titles with non-ASCII characters survive intact.
- Each topic is its own request and records `mark_delivered()`, so a retry never repeats a topic that already accepted the message. Blipr is added to the delivery tracking fleet and retry tables.
- On failure the server's `error` text is logged (for example `Topic not found, error=404`).
- `tests/test_plugin_blipr.py` covers URL parsing, `url()` round trips, privacy masking of the token, priority mapping, the JSON payload and headers, protected topic paths, the Bearer token, error codes, and multiple topics. Coverage of `apprise/plugins/blipr.py` is 100%.

## Testing
Anyone can help test as follows:
```bash
# Create a virtual environment
python3 -m venv apprise

# Change into our new directory
cd apprise

# Activate our virtual environment
source bin/activate

# Install the branch
pip install git+https://github.com/caronc/apprise.git@<this.branch-name>

# If you have cloned the branch and have tox available to you:
tox -e apprise -- -t "Test Title" -b "Test Message" \
    blipr://demo-feed?priority=min
```

`demo-feed` is a public topic on blipr.dev; subscribe to it in the app to see the message arrive.
