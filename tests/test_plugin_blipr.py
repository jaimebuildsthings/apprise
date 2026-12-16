# BSD 2-Clause License
#
# Apprise - Push Notification Library.
# Copyright (c) 2026, Chris Caron <lead2gold@gmail.com>
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:
#
# 1. Redistributions of source code must retain the above copyright notice,
#    this list of conditions and the following disclaimer.
#
# 2. Redistributions in binary form must reproduce the above copyright notice,
#    this list of conditions and the following disclaimer in the documentation
#    and/or other materials provided with the distribution.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
# ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE
# LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
# CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
# SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
# INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
# CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
# ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
# POSSIBILITY OF SUCH DAMAGE.

from json import dumps, loads

# Disable logging for a cleaner testing output
import logging
from unittest import mock

from helpers import AppriseURLTester
import pytest
import requests

import apprise
from apprise import NotifyFormat, NotifyType
from apprise.exception import AppriseImproperlyConfigured
from apprise.plugins.blipr import BliprMode, BliprPriority, NotifyBlipr

logging.disable(logging.CRITICAL)

# A sample (fake) Blipr token
TOKEN = "blipr_pk_" + "a1B2c3D4" * 5

# A successful publish response
GOOD_RESPONSE = dumps({"id": "0193a7f2", "topic": "my-topic"})

# Our Testing URLs
apprise_url_tests = (
    (
        "blipr://",
        {
            # Initializes okay (as cloud mode) but has no topics to notify
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "response": False,
        },
    ),
    (
        "bliprs://",
        {
            # Initializes okay (as cloud mode) but has no topics to notify
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "response": False,
        },
    ),
    (
        "blipr://:@/",
        {
            # Initializes okay (as cloud mode) but has no topics to notify
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "response": False,
        },
    ),
    (
        # No valid topics
        "blipr://localhost/#/!/@",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "response": False,
        },
    ),
    (
        # Self-hosted mode requires a hostname
        "blipr://?mode=private",
        {
            "instance": AppriseImproperlyConfigured,
        },
    ),
    (
        # Invalid mode
        "blipr://my-topic?mode=invalid",
        {
            "instance": AppriseImproperlyConfigured,
        },
    ),
    (
        # Invalid token
        "blipr://my-topic?token=%20!",
        {
            "instance": AppriseImproperlyConfigured,
        },
    ),
    (
        # Cloud mode; a single topic
        "blipr://my-topic",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "privacy_url": "blipr://my-topic",
        },
    ),
    (
        # Cloud mode; several topics
        "blipr://topic1/topic2/topic3",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
        },
    ),
    (
        # Cloud mode with a token
        f"blipr://{TOKEN}@my-topic",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "privacy_url": "blipr://b...4@my-topic",
        },
    ),
    (
        # Cloud mode with a token as an argument
        f"bliprs://my-topic?token={TOKEN}",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "privacy_url": "blipr://b...4@my-topic",
        },
    ),
    (
        # Cloud mode enforced by the blipr.dev hostname
        f"blipr://{TOKEN}@blipr.dev/@jaime/deploys",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "privacy_url": "blipr://b...4@blipr.dev/@jaime/deploys",
        },
    ),
    (
        # A protected topic with an encoded @
        f"blipr://{TOKEN}@blipr.dev/%40jaime/deploys/public-topic",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
        },
    ),
    (
        # A protected topic in place of the hostname
        f"blipr://{TOKEN}@%40jaime/deploys",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
        },
    ),
    (
        # Topics via the to= argument
        "blipr://?to=@jaime/deploys,my-topic",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
        },
    ),
    (
        # Priority, tags and click
        "blipr://my-topic?priority=high&tags=warning,disk"
        "&click=https://example.com",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "url_matches": r"priority=high",
        },
    ),
    (
        # Numeric priority and the xtags spelling
        "blipr://my-topic?priority=5&xtags=rotating_light",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "url_matches": r"priority=max",
        },
    ),
    (
        # An invalid priority falls back to the notification type
        "blipr://my-topic?priority=invalid",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
        },
    ),
    (
        # Markdown
        "blipr://my-topic?format=markdown",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
        },
    ),
    (
        # Self-hosted; detected by the hostname
        "blipr://blipr.example.com/my-topic",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "privacy_url": "blipr://blipr.example.com/my-topic",
        },
    ),
    (
        # Self-hosted over https with a port and a token
        f"bliprs://{TOKEN}@blipr.example.com:8443/@jaime/deploys/topic2",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "privacy_url": (
                "bliprs://b...4@blipr.example.com:8443/@jaime/deploys/topic2"
            ),
        },
    ),
    (
        # Self-hosted; detected by the port
        "blipr://myserver:8080/my-topic",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
        },
    ),
    (
        # Self-hosted; localhost and an IP address
        "blipr://localhost/my-topic",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
        },
    ),
    (
        "blipr://10.0.0.5/my-topic",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
        },
    ),
    (
        # Self-hosted; a single label hostname needs mode=private
        "blipr://myserver/my-topic?mode=private",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "privacy_url": "blipr://myserver/my-topic",
        },
    ),
    (
        # The token as a password is also accepted
        f"blipr://user:{TOKEN}@localhost/my-topic",
        {
            "instance": NotifyBlipr,
            "requests_response_text": GOOD_RESPONSE,
            "privacy_url": "blipr://b...4@localhost/my-topic",
        },
    ),
    (
        "blipr://my-topic",
        {
            "instance": NotifyBlipr,
            # force a failure
            "response": False,
            "requests_response_code": requests.codes.internal_server_error,
        },
    ),
    (
        "blipr://my-topic",
        {
            "instance": NotifyBlipr,
            # throw a bizarre code forcing us to fail to look it up
            "response": False,
            "requests_response_code": 999,
        },
    ),
    (
        "blipr://my-topic",
        {
            "instance": NotifyBlipr,
            # Throws a series of i/o exceptions with this flag
            # is set and tests that we gracefully handle them
            "test_requests_exceptions": True,
        },
    ),
)


def test_plugin_blipr_urls():
    """NotifyBlipr() Apprise URLs."""

    # Run our general tests
    AppriseURLTester(tests=apprise_url_tests).run_all()


def _ok_response():
    """A successful Blipr response."""
    response = mock.Mock()
    response.status_code = requests.codes.ok
    response.content = GOOD_RESPONSE.encode("utf-8")
    return response


@mock.patch("requests.post")
def test_plugin_blipr_cloud_payload(mock_post):
    """NotifyBlipr() Cloud mode payload and headers."""
    mock_post.return_value = _ok_response()

    obj = apprise.Apprise.instantiate(
        f"blipr://{TOKEN}@my-topic?priority=low&tags=warning,disk"
        "&click=https://example.com/details"
    )
    assert isinstance(obj, NotifyBlipr)
    assert obj.mode == BliprMode.CLOUD
    assert obj.notify(title="Heads up ✓", body="Disk is full") is True

    assert mock_post.call_count == 1
    assert mock_post.call_args[0][0] == "https://blipr.dev/blip/my-topic"

    headers = mock_post.call_args[1]["headers"]
    assert headers["Authorization"] == f"Bearer {TOKEN}"
    assert headers["Content-Type"] == "application/json"

    payload = loads(mock_post.call_args[1]["data"])
    assert payload == {
        "message": "Disk is full",
        "title": "Heads up ✓",
        "priority": BliprPriority.LOW,
        "tags": ["disk", "warning"],
        "click": "https://example.com/details",
    }


@mock.patch("requests.post")
def test_plugin_blipr_private_and_protected(mock_post):
    """NotifyBlipr() Self-hosted mode and protected topic paths."""
    mock_post.return_value = _ok_response()

    obj = apprise.Apprise.instantiate(
        "bliprs://blipr.example.com:8443/%40Jaime/deploys/public-topic"
    )
    assert isinstance(obj, NotifyBlipr)
    assert obj.mode == BliprMode.PRIVATE
    assert len(obj) == 2
    assert obj.notify(body="body") is True

    urls = sorted(call[0][0] for call in mock_post.call_args_list)
    assert urls == [
        "https://blipr.example.com:8443/blip/@jaime/deploys",
        "https://blipr.example.com:8443/blip/public-topic",
    ]

    # No token; no Authorization header
    assert "Authorization" not in mock_post.call_args[1]["headers"]

    # Plain http when not secure
    mock_post.reset_mock()
    obj = apprise.Apprise.instantiate("blipr://localhost/my-topic")
    assert obj.notify(body="body") is True
    assert mock_post.call_args[0][0] == "http://localhost/blip/my-topic"

    # A protected topic and a hostname written as @handle
    for url in (
        f"blipr://{TOKEN}@@jaime/deploys",
        "blipr://@jaime/deploys",
        "blipr://?to=@jaime/deploys",
    ):
        mock_post.reset_mock()
        obj = apprise.Apprise.instantiate(url)
        assert obj.topics == ["@jaime/deploys"]
        assert obj.notify(body="body") is True
        assert (
            mock_post.call_args[0][0]
            == "https://blipr.dev/blip/@jaime/deploys"
        )

        # Our url() places the protected topic after blipr.dev
        assert "blipr.dev/@jaime/deploys" in obj.url()

    # Invalid protected topics are ignored
    obj = NotifyBlipr(
        targets=["@1abc/topic", "@ab/topic", "@jaime/", "@jaime/bad!"]
    )
    assert obj.topics == []
    assert obj.notify(body="body") is False


@mock.patch("requests.post")
def test_plugin_blipr_priorities(mock_post):
    """NotifyBlipr() Priority mapping."""
    mock_post.return_value = _ok_response()

    for priority, expected in (
        ("1", BliprPriority.MIN),
        ("min", BliprPriority.MIN),
        ("2", BliprPriority.LOW),
        ("low", BliprPriority.LOW),
        ("moderate", BliprPriority.LOW),
        ("3", BliprPriority.NORMAL),
        ("default", BliprPriority.NORMAL),
        ("normal", BliprPriority.NORMAL),
        ("4", BliprPriority.HIGH),
        ("high", BliprPriority.HIGH),
        ("5", BliprPriority.MAX),
        ("max", BliprPriority.MAX),
        ("emergency", BliprPriority.MAX),
        ("urgent", BliprPriority.MAX),
        (4, BliprPriority.HIGH),
    ):
        obj = NotifyBlipr(targets="my-topic", priority=priority)
        assert obj.priority == expected

        # The url() always survives a round trip
        obj_cmp = apprise.Apprise.instantiate(obj.url())
        assert obj_cmp.priority == expected

        mock_post.reset_mock()
        assert obj.notify(body="body", notify_type=NotifyType.FAILURE)
        assert loads(mock_post.call_args[1]["data"])["priority"] == expected

    # Without a priority, it follows the notification type
    obj = NotifyBlipr(targets="my-topic", priority="  ")
    assert obj.priority is None
    assert "priority=" not in obj.url()
    for notify_type, expected in (
        (NotifyType.INFO, BliprPriority.NORMAL),
        (NotifyType.SUCCESS, BliprPriority.NORMAL),
        (NotifyType.WARNING, BliprPriority.HIGH),
        (NotifyType.FAILURE, BliprPriority.HIGH),
    ):
        mock_post.reset_mock()
        assert obj.notify(body="body", notify_type=notify_type)
        assert loads(mock_post.call_args[1]["data"])["priority"] == expected


@mock.patch("requests.post")
def test_plugin_blipr_markdown(mock_post):
    """NotifyBlipr() Markdown follows the Apprise body format."""
    mock_post.return_value = _ok_response()

    obj = apprise.Apprise.instantiate("blipr://my-topic?format=markdown")
    assert obj.notify(body="**bold**", body_format=NotifyFormat.MARKDOWN)
    payload = loads(mock_post.call_args[1]["data"])
    assert payload["markdown"] is True
    assert payload["message"] == "**bold**"

    # Plain text by default
    mock_post.reset_mock()
    obj = apprise.Apprise.instantiate("blipr://my-topic")
    assert obj.notify(body="**bold**")
    payload = loads(mock_post.call_args[1]["data"])
    assert "markdown" not in payload
    assert "title" not in payload


@mock.patch("requests.post")
def test_plugin_blipr_errors(mock_post):
    """NotifyBlipr() Error responses."""

    obj = apprise.Apprise.instantiate("blipr://topic1/topic2")
    for code, error in (
        (401, "Invalid token"),
        (402, "Daily limit reached"),
        (403, "Token can not write to this topic"),
        (404, "Topic not found"),
        (429, "Too many requests"),
    ):
        response = mock.Mock()
        response.status_code = code
        response.content = dumps({"code": "error", "error": error}).encode()
        mock_post.return_value = response
        mock_post.reset_mock()

        with mock.patch.object(obj.logger, "warning") as mock_warning:
            assert obj.notify(body="body") is False

        # Every topic was attempted, and the server's reason was logged
        assert mock_post.call_count == 2
        assert error in mock_warning.call_args[0][0]

    # A response that is not JSON
    for content in (b"<html/>", None, b"[]"):
        response = mock.Mock()
        response.status_code = 500
        response.content = content
        mock_post.return_value = response
        assert obj.notify(body="body") is False


def test_plugin_blipr_edge_cases():
    """NotifyBlipr() Edge Cases."""
    with pytest.raises(AppriseImproperlyConfigured):
        NotifyBlipr(targets="my-topic", token="bad token")

    with pytest.raises(AppriseImproperlyConfigured):
        NotifyBlipr(targets="my-topic", mode="bogus")

    with pytest.raises(AppriseImproperlyConfigured):
        NotifyBlipr(targets="my-topic", mode=BliprMode.PRIVATE)

    # No topics; len() still counts our one target
    obj = NotifyBlipr()
    assert len(obj) == 1
    assert obj.url().startswith("blipr://blipr.dev/")

    # Identifiers differ by token and by host
    assert (
        NotifyBlipr(targets="a").url_id()
        != NotifyBlipr(targets="a", token=TOKEN).url_id()
    )
    assert (
        apprise.Apprise.instantiate("blipr://localhost/a").url_id()
        != apprise.Apprise.instantiate("blipr://a").url_id()
    )


def test_plugin_blipr_native_urls():
    """NotifyBlipr() Native URLs."""
    results = NotifyBlipr.parse_native_url(
        "https://blipr.dev/blip/@jaime/deploys?priority=high"
    )
    assert results["mode"] == BliprMode.CLOUD
    assert results["targets"] == ["@jaime/deploys"]
    assert results["priority"] == "high"

    results = NotifyBlipr.parse_native_url(
        "https://blipr.dev/api/notify/my-topic"
    )
    assert results["targets"] == ["my-topic"]

    assert NotifyBlipr.parse_native_url("https://example.com/blip/a") is None

    obj = apprise.Apprise.instantiate("https://blipr.dev/blip/my-topic")
    assert isinstance(obj, NotifyBlipr)
    assert obj.topics == ["my-topic"]


def test_plugin_blipr_config_xtags():
    """NotifyBlipr() Tags never collide with Apprise tags."""
    content = """
    urls:
      - blipr://my-topic:
          - tag: apprise_tag
            xtags: warning,disk
    """
    ac = apprise.AppriseConfig()
    assert ac.add_config(content=content) is True

    aobj = apprise.Apprise()
    aobj.add(ac)
    assert len(aobj) == 1

    obj = next(iter(aobj.find(tag="apprise_tag")))
    assert isinstance(obj, NotifyBlipr)
    assert obj.xtags == ["disk", "warning"]
