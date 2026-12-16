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

# Blipr delivers push notifications to iPhone.
#
# API: https://blipr.dev/docs/publishing
#
# A topic is either public (my-topic) or protected and owned by a
# handle (@handle/my-topic). Topics must already exist; subscribe to one in
# the Blipr app to create it.
#
# Examples:
#   blipr://my-topic
#   blipr://my-topic/another-topic
#   blipr://{token}@my-topic
#   blipr://{token}@blipr.dev/@handle/my-topic
#   blipr://blipr.local:8080/my-topic
#   bliprs://{token}@blipr.example.com/@handle/my-topic
#
from contextlib import suppress
from json import dumps, loads
import re

import requests

from ..common import NotifyFormat, NotifyType
from ..exception import AppriseImproperlyConfigured
from ..locale import gettext_lazy as _
from ..utils.parse import is_ipaddr, parse_list, validate_regex
from .base import NotifyBase


class BliprMode:
    """Define Blipr Notification Modes."""

    # Post to the hosted service at blipr.dev
    CLOUD = "cloud"

    # Post to a self-hosted Blipr server
    PRIVATE = "private"


BLIPR_MODES = (
    BliprMode.CLOUD,
    BliprMode.PRIVATE,
)


class BliprPriority:
    """Blipr Priority Definitions."""

    MIN = 1
    LOW = 2
    NORMAL = 3
    HIGH = 4
    MAX = 5


BLIPR_PRIORITIES = {
    # Note: This also acts as a reverse lookup mapping
    BliprPriority.MIN: "min",
    BliprPriority.LOW: "low",
    BliprPriority.NORMAL: "default",
    BliprPriority.HIGH: "high",
    BliprPriority.MAX: "max",
}

BLIPR_PRIORITY_MAP = {
    # Maps against string 'min'
    "mi": BliprPriority.MIN,
    # Maps against string 'low'
    "l": BliprPriority.LOW,
    # Maps against string 'moderate'
    "mo": BliprPriority.LOW,
    # Maps against string 'default'
    "d": BliprPriority.NORMAL,
    # Maps against string 'normal'
    "n": BliprPriority.NORMAL,
    # Maps against string 'high'
    "h": BliprPriority.HIGH,
    # Maps against string 'max'
    "ma": BliprPriority.MAX,
    # Maps against string 'emergency'
    "e": BliprPriority.MAX,
    # Maps against string 'urgent'
    "u": BliprPriority.MAX,
    # Support Blipr's own 1-5 values as well
    "1": BliprPriority.MIN,
    "2": BliprPriority.LOW,
    "3": BliprPriority.NORMAL,
    "4": BliprPriority.HIGH,
    "5": BliprPriority.MAX,
}

# The priority used when one is not explicitly set; it follows the
# Apprise notification type. Level 5 is never chosen automatically since it
# breaks through Focus on the device.
BLIPR_NOTIFY_TYPE_PRIORITY = {
    NotifyType.INFO: BliprPriority.NORMAL,
    NotifyType.SUCCESS: BliprPriority.NORMAL,
    NotifyType.WARNING: BliprPriority.HIGH,
    NotifyType.FAILURE: BliprPriority.HIGH,
}

# A public topic
BLIPR_PUBLIC_TOPIC_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

# A protected topic owned by a handle: @handle/topic
BLIPR_PROTECTED_TOPIC_RE = re.compile(
    r"^@(?P<handle>[a-z_][a-z0-9_]{2,29})/(?P<topic>[A-Za-z0-9_-]{1,64})$",
    re.IGNORECASE,
)


class NotifyBlipr(NotifyBase):
    """A wrapper for Blipr Notifications."""

    # The default descriptive name associated with the Notification
    service_name = "Blipr"

    # The services URL
    service_url = "https://blipr.dev/"

    # Insecure protocol (for self-hosted servers)
    protocol = "blipr"

    # The default secure protocol
    secure_protocol = "bliprs"

    # A URL that takes you to the setup/help of the specific protocol
    setup_url = "https://appriseit.com/services/blipr/"

    # Default upstream/cloud host if none is defined
    cloud_notify_url = "https://blipr.dev"

    # Blipr renders Markdown when it is flagged as such
    notify_format = NotifyFormat.TEXT

    # if our hostname matches the following we automatically enforce
    # cloud mode
    __auto_cloud_host = re.compile(r"^(www\.)?blipr\.dev$", re.IGNORECASE)

    # Detects a URL whose hostname is written as @handle (blipr://@handle/topic
    # or blipr://{token}@@handle/topic)
    __handle_host = re.compile(r"^\s*[a-z]+://([^/?#@]*@)?@", re.IGNORECASE)

    # Define object templates
    templates = (
        "{schema}://{topic}",
        "{schema}://{token}@{topic}",
        "{schema}://{host}/{targets}",
        "{schema}://{host}:{port}/{targets}",
        "{schema}://{token}@{host}/{targets}",
        "{schema}://{token}@{host}:{port}/{targets}",
    )

    # Define our template tokens
    template_tokens = dict(
        NotifyBase.template_tokens,
        **{
            "host": {
                "name": _("Hostname"),
                "type": "string",
            },
            "port": {
                "name": _("Port"),
                "type": "int",
                "min": 1,
                "max": 65535,
            },
            "token": {
                "name": _("Token"),
                "type": "string",
                "private": True,
                "regex": (r"^[A-Za-z0-9_-]+$", ""),
            },
            "topic": {
                "name": _("Topic"),
                "type": "string",
                "map_to": "targets",
                "regex": (r"^[A-Za-z0-9_-]{1,64}$", ""),
            },
            "targets": {
                "name": _("Targets"),
                "type": "list:string",
                "required": True,
            },
        },
    )

    # Define our template arguments
    template_args = dict(
        NotifyBase.template_args,
        **{
            "priority": {
                "name": _("Priority"),
                "type": "choice:int",
                "values": BLIPR_PRIORITIES,
            },
            "xtags": {
                "name": _("Tags"),
                "type": "string",
            },
            "click": {
                "name": _("Click"),
                "type": "string",
            },
            "mode": {
                "name": _("Mode"),
                "type": "choice:string",
                "values": BLIPR_MODES,
                "default": BliprMode.CLOUD,
            },
            "token": {
                "alias_of": "token",
            },
            "to": {
                "alias_of": "targets",
            },
        },
    )

    def __init__(
        self,
        targets=None,
        token=None,
        priority=None,
        xtags=None,
        click=None,
        mode=None,
        **kwargs,
    ):
        """Initialize Blipr Object."""
        super().__init__(**kwargs)

        # Prepare our mode
        self.mode = (
            mode.strip().lower()
            if isinstance(mode, str)
            else self.template_args["mode"]["default"]
        )

        if self.mode not in BLIPR_MODES:
            msg = f"An invalid Blipr Mode ({mode}) was specified."
            self.logger.warning(msg)
            raise AppriseImproperlyConfigured(msg)

        if self.mode == BliprMode.PRIVATE and not self.host:
            msg = "A self-hosted Blipr server requires a hostname."
            self.logger.warning(msg)
            raise AppriseImproperlyConfigured(msg)

        # An optional account or topic token
        self.token = None
        if token:
            self.token = validate_regex(
                token, *self.template_tokens["token"]["regex"]
            )
            if not self.token:
                msg = "An invalid Blipr Token was specified."
                self.logger.warning(msg)
                raise AppriseImproperlyConfigured(msg)

        # The Priority of the message; None lets the notification type
        # decide at send time
        self.priority = None
        if priority is not None and str(priority).strip():
            self.priority = next(
                (
                    v
                    for k, v in BLIPR_PRIORITY_MAP.items()
                    if str(priority).strip().lower().startswith(k)
                ),
                None,
            )
            if self.priority is None:
                self.logger.warning(
                    f"An invalid Blipr priority ({priority}) was specified; "
                    "the notification type will be used instead."
                )

        # Any optional tags to attach to the notification
        self.xtags = parse_list(xtags)

        # A URL opened when the notification is tapped
        self.click = click if isinstance(click, str) and click else None

        # Build our list of topics
        self.topics = []
        for entry in parse_list(targets):
            topic = self.normalize_topic(entry)
            if not topic:
                self.logger.warning(
                    f"A specified Blipr topic ({entry}) is invalid and will "
                    "be ignored"
                )
                continue

            self.topics.append(topic)

        return

    @staticmethod
    def normalize_topic(topic):
        """Returns the topic in its canonical form, or None if it is not
        valid."""
        topic = topic.strip() if isinstance(topic, str) else ""
        if BLIPR_PUBLIC_TOPIC_RE.match(topic):
            return topic

        result = BLIPR_PROTECTED_TOPIC_RE.match(topic)
        if result:
            # Handles are always lowercase
            return "@{}/{}".format(
                result.group("handle").lower(), result.group("topic")
            )

        return None

    def send(self, body, title="", notify_type=NotifyType.INFO, **kwargs):
        """Perform Blipr Notification."""

        if not self.topics:
            # We have nothing to notify; we're done
            self.logger.warning("There are no Blipr topics to notify")
            return False

        if self.mode == BliprMode.CLOUD:
            notify_url = self.cloud_notify_url

        else:  # BliprMode.PRIVATE
            schema = "https" if self.secure else "http"
            notify_url = f"{schema}://{self.host}"
            if isinstance(self.port, int):
                notify_url += f":{self.port}"

        # Prepare our headers
        headers = {
            "User-Agent": self.app_id,
            "Content-Type": "application/json",
        }

        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        # Prepare our payload; JSON keeps a non-ASCII title intact where an
        # HTTP header could not carry it
        payload = {
            "message": body,
            "priority": (
                self.priority
                if self.priority
                else BLIPR_NOTIFY_TYPE_PRIORITY.get(
                    notify_type, BliprPriority.NORMAL
                )
            ),
        }

        if title:
            payload["title"] = title

        if self.xtags:
            payload["tags"] = self.xtags

        if self.click:
            payload["click"] = self.click

        if self.notify_format == NotifyFormat.MARKDOWN:
            payload["markdown"] = True

        # error tracking (used for function return)
        has_error = False

        for topic in self.topics:
            # Skip a topic that already accepted this message so a retry
            # does not deliver it twice.
            if self.is_delivered(topic):
                continue

            # The @ and / of a protected topic are sent as-is
            url = "{}/blip/{}".format(
                notify_url, NotifyBlipr.quote(topic, safe="@/")
            )

            self.logger.debug(
                f"Blipr POST URL: {url} "
                f"(cert_verify={self.verify_certificate!r})"
            )
            self.logger.debug(f"Blipr Payload: {payload!s}")

            # Always call throttle before any remote server i/o is made
            self.throttle()

            try:
                r = requests.post(
                    url,
                    data=dumps(payload),
                    headers=headers,
                    verify=self.verify_certificate,
                    timeout=self.request_timeout,
                    allow_redirects=self.redirects,
                )

                if r.status_code != requests.codes.ok:
                    # We had a problem
                    status_str = NotifyBlipr.http_response_code_lookup(
                        r.status_code
                    )

                    # Blipr explains itself with {"code", "error"};
                    # ValueError = r.content is Unparsable
                    # TypeError = r.content is None
                    # AttributeError = the JSON is not an object
                    with suppress(AttributeError, TypeError, ValueError):
                        status_str = loads(r.content).get("error", status_str)

                    self.logger.warning(
                        "Failed to send Blipr notification to topic '{}': "
                        "{}{}error={}.".format(
                            topic,
                            status_str,
                            ", " if status_str else "",
                            r.status_code,
                        )
                    )

                    self.logger.debug(
                        "Response Details:\r\n%r", (r.content or b"")[:2000]
                    )

                    # Mark our failure, but continue to move on
                    has_error = True
                    continue

                self.logger.info(
                    f"Sent Blipr notification to topic '{topic}'."
                )

                # Delivered; a retry can safely skip this topic.
                self.mark_delivered(topic)

            except requests.RequestException as e:
                self.logger.warning(
                    "A Connection error occurred sending Blipr "
                    f"notification to topic '{topic}'."
                )
                self.logger.debug(f"Socket Exception: {e!s}")

                # Mark our failure
                has_error = True

        return not has_error

    @property
    def url_identifier(self):
        """Returns all of the identifiers that make this URL unique from
        another simliar one.

        Targets or end points should never be identified here.
        """
        if self.mode == BliprMode.CLOUD:
            return (self.secure_protocol, "blipr.dev", 443, self.token)

        return (
            self.secure_protocol if self.secure else self.protocol,
            self.host,
            self.port if self.port else (443 if self.secure else 80),
            self.token,
        )

    def url(self, privacy=False, *args, **kwargs):
        """Returns the URL built dynamically based on specified arguments."""

        params = {}

        if self.priority:
            params["priority"] = BLIPR_PRIORITIES[self.priority]

        if self.xtags:
            params["xtags"] = ",".join(self.xtags)

        if self.click:
            params["click"] = self.click

        if self.mode == BliprMode.PRIVATE:
            # Detection relies on the hostname; be explicit to be safe
            params["mode"] = self.mode

        params.update(self.url_parameters(privacy=privacy, *args, **kwargs))

        auth = (
            "{token}@".format(token=self.pprint(self.token, privacy, safe=""))
            if self.token
            else ""
        )

        topics = "/".join(
            [NotifyBlipr.quote(x, safe="@/") for x in self.topics]
        )

        if self.mode == BliprMode.PRIVATE:
            default_port = 443 if self.secure else 80
            return "{schema}://{auth}{host}{port}/{topics}?{params}".format(
                schema=self.secure_protocol if self.secure else self.protocol,
                auth=auth,
                host=self.host,
                port=(
                    ""
                    if self.port is None or self.port == default_port
                    else f":{self.port}"
                ),
                topics=topics,
                params=NotifyBlipr.urlencode(params),
            )

        # Cloud mode; a protected topic can not take the place of the
        # hostname so it is listed after blipr.dev instead
        return "{schema}://{auth}{prefix}{topics}?{params}".format(
            schema=self.protocol,
            auth=auth,
            prefix=(
                "blipr.dev/"
                if not self.topics or self.topics[0].startswith("@")
                else ""
            ),
            topics=topics,
            params=NotifyBlipr.urlencode(params),
        )

    def __len__(self):
        """Returns the number of targets associated with this notification."""
        return 1 if not self.topics else len(self.topics)

    @staticmethod
    def parse_url(url):
        """Parses the URL and returns enough arguments that can allow us to re-
        instantiate this object."""
        results = NotifyBase.parse_url(url, verify_host=False)
        if not results:
            # We're done early as we couldn't load the results
            return results

        # Acquire our targets/topics
        results["targets"] = NotifyBlipr.split_path(results["fullpath"])

        # Our token; either specified as an argument or as the user
        if "token" in results["qsd"] and len(results["qsd"]["token"]):
            results["token"] = NotifyBlipr.unquote(results["qsd"]["token"])

        elif results["password"]:
            results["token"] = NotifyBlipr.unquote(results["password"])

        elif results["user"]:
            results["token"] = NotifyBlipr.unquote(results["user"])

        if "priority" in results["qsd"] and len(results["qsd"]["priority"]):
            results["priority"] = NotifyBlipr.unquote(
                results["qsd"]["priority"]
            )

        # Support both 'xtags' (canonical) and 'tags'. Storing as 'xtags'
        # prevents the config parser from treating these as Apprise tags.
        raw_xtags = (
            results["qsd"].get("xtags") or results["qsd"].get("tags") or ""
        )
        if raw_xtags:
            results["xtags"] = parse_list(NotifyBlipr.unquote(raw_xtags))

        if "click" in results["qsd"] and len(results["qsd"]["click"]):
            results["click"] = NotifyBlipr.unquote(results["qsd"]["click"])

        host = results["host"] or ""
        if "mode" in results["qsd"] and results["qsd"]["mode"]:
            results["mode"] = NotifyBlipr.unquote(
                results["qsd"]["mode"].strip().lower()
            )

        elif NotifyBlipr.__auto_cloud_host.match(host):
            results["mode"] = BliprMode.CLOUD

        else:
            # A topic never contains a period; so a hostname with one (or
            # with a port, an IP address, or localhost) is a private server
            results["mode"] = (
                BliprMode.PRIVATE
                if (
                    "." in host
                    or results["port"]
                    or is_ipaddr(host)
                    or host.lower() == "localhost"
                )
                else BliprMode.CLOUD
            )

        if results["mode"] == BliprMode.CLOUD:
            if host and not NotifyBlipr.__auto_cloud_host.match(host):
                # The hostname is our first topic; it is the handle of a
                # protected topic when written as @handle (or %40handle)
                topic = NotifyBlipr.unquote(host)
                if NotifyBlipr.__handle_host.match(url):
                    topic = f"@{topic}"

                results["targets"].insert(0, topic)

            # Our hostname is not used in cloud mode
            results["host"] = None
            results["port"] = None

        # Re-assemble any protected topic (@handle/topic) that was split
        # apart on its slash
        entries = results["targets"]
        results["targets"] = []
        while entries:
            entry = entries.pop(0)
            if entry.startswith("@") and "/" not in entry and entries:
                entry = "{}/{}".format(entry, entries.pop(0))

            results["targets"].append(entry)

        # The 'to' makes it easier to use yaml configuration
        if "to" in results["qsd"] and len(results["qsd"]["to"]):
            results["targets"] += NotifyBlipr.parse_list(results["qsd"]["to"])

        # A token is never a username
        results["user"] = None
        results["password"] = None

        return results

    @staticmethod
    def parse_native_url(url):
        """
        Support https://blipr.dev/blip/topic
        """

        result = re.match(
            r"^https?://(www\.)?blipr\.dev/(blip|api/notify)"
            r"(?P<topics>/[^?]+)"
            r"(?P<params>\?.+)?$",
            url,
            re.I,
        )

        if result:
            return NotifyBlipr.parse_url(
                "{schema}://blipr.dev{topics}{params}".format(
                    schema=NotifyBlipr.secure_protocol,
                    topics=result.group("topics"),
                    params=(
                        ""
                        if not result.group("params")
                        else result.group("params")
                    ),
                )
            )

        return None
