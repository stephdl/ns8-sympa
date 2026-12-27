//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

import assert from "node:assert/strict";
import test from "node:test";
import {
  healthWarnings,
  incomingCard,
  isConfigured,
  mailNotChecked,
  outgoingCard,
  unreadValues,
} from "../../../ui/src/health.js";

const NAMES = [
  "sympa",
  "sympa-app",
  "postfix-app",
  "postgresql-app",
  "wwsympa-app",
];

function status(overrides = {}, all = {}) {
  return {
    services: NAMES.map((name) => ({
      name,
      active: true,
      enabled: false,
      failed: false,
      ...all,
      ...overrides[name],
    })),
  };
}

const stopped = status({}, { active: false });

function health(overrides = {}) {
  return {
    host: "sympa.example.org",
    user_domain: "example.org",
    has_route: true,
    smarthost_enabled: true,
    mail_module: "mail1",
    user_domain_found: true,
    web_answers: true,
    lists: { total: 1, subscriptions: 2 },
    queue: { waiting: 0, stuck: 0, stuck_reason: null },
    ...overrides,
  };
}

const allNull = health({
  has_route: null,
  smarthost_enabled: null,
  mail_module: null,
  user_domain_found: null,
  web_answers: null,
  lists: null,
  queue: null,
});

function mailLink(overrides = {}) {
  return {
    mail_module: "mail1",
    mail_server_read: true,
    relay_rule_ok: true,
    missing_addresses: 0,
    ...overrides,
  };
}

const nothingAsked = {
  mail_server_read: null,
  relay_rule_ok: null,
  missing_addresses: null,
};

const queue = (waiting, stuck = 0) => ({ waiting, stuck, stuck_reason: null });

test("is configured when get-health reports a host", () => {
  assert.equal(isConfigured({ health: health(), status: stopped }), true);
});

test("is not configured without a host, even with an active service", () => {
  const input = { health: health({ host: "" }), status: status() };
  assert.equal(isConfigured(input), false);
});

test("guesses a configured instance from its services", () => {
  const cases = [
    status(),
    status({ sympa: { enabled: true } }, { active: false }),
    status({ "postfix-app": { active: true } }, { active: false }),
  ];
  for (const value of cases) {
    assert.equal(isConfigured({ health: null, status: value }), true);
  }
});

test("does not know when nothing tells", () => {
  const cases = [
    { status: stopped },
    { status: status({ sympa: { failed: true } }, { active: false }) },
    {},
    { status: status(), statusFailed: true },
  ];
  for (const input of cases) {
    assert.equal(isConfigured(input), null);
  }
});

test("supposes a configured instance when get-health failed", () => {
  assert.equal(isConfigured({ healthFailed: true }), true);
  assert.equal(isConfigured({ healthFailed: true, status: stopped }), true);
});

test("raises no warning on good, unread or missing values", () => {
  for (const value of [health(), allNull, null]) {
    assert.deepEqual(healthWarnings(value), []);
  }
});

test("raises each warning alone", () => {
  const cases = [
    [{ has_route: false }, "not_published"],
    [{ web_answers: false }, "web"],
    [{ mail_module: "" }, "mail_server_gone"],
    [{ smarthost_enabled: false }, "no_smarthost"],
    [{ user_domain_found: false }, "user_domain"],
    [{ queue: queue(3, 2) }, "stuck"],
  ];
  for (const [overrides, name] of cases) {
    assert.deepEqual(healthWarnings(health(overrides)), [name]);
  }
});

test("orders the warnings and drops stuck without a smarthost", () => {
  const value = health({
    has_route: false,
    web_answers: false,
    mail_module: "",
    smarthost_enabled: false,
    user_domain_found: false,
    queue: queue(3, 2),
  });
  assert.deepEqual(healthWarnings(value), [
    "not_published",
    "web",
    "mail_server_gone",
    "no_smarthost",
    "user_domain",
  ]);
});

test("reports stuck mail when the smarthost is unread", () => {
  const value = health({ smarthost_enabled: null, queue: queue(3, 2) });
  assert.deepEqual(healthWarnings(value), ["stuck"]);
});

test("does not warn about mail that waits but is not stuck", () => {
  assert.deepEqual(healthWarnings(health({ queue: queue(3) })), []);
});

test("does not warn without a user domain", () => {
  const value = health({ user_domain: "", user_domain_found: null });
  assert.deepEqual(healthWarnings(value), []);
  assert.deepEqual(unreadValues({ health: value, status: status() }), []);
});

test("names nothing when all is read", () => {
  assert.deepEqual(unreadValues({ health: health(), status: status() }), []);
});

test("names every unread value, in order, when all services run", () => {
  assert.deepEqual(unreadValues({ health: allNull, status: status() }), [
    "web",
    "lists",
    "queue",
    "route",
    "smarthost",
    "mail_server",
    "user_domain",
  ]);
});

test("names nothing when all services are stopped", () => {
  assert.deepEqual(unreadValues({ health: allNull, status: stopped }), []);
});

test("ignores the value of a stopped service", () => {
  const value = status({ "postfix-app": { active: false } });
  const names = (overrides) =>
    unreadValues({ health: health(overrides), status: value });
  assert.deepEqual(names({ queue: null }), []);
  assert.deepEqual(names({ lists: null }), ["lists"]);
  assert.deepEqual(names({ has_route: null }), []);
});

test("names an unread route when all services run", () => {
  const input = { health: health({ has_route: null }), status: status() };
  assert.deepEqual(unreadValues(input), ["route"]);
});

test("does not name a web interface that does not answer", () => {
  const input = { health: health({ web_answers: false }), status: status() };
  assert.deepEqual(unreadValues(input), []);
});

test("names nothing without both reads", () => {
  const cases = [
    { health: allNull, status: status(), statusFailed: true },
    { health: allNull },
    { health: allNull, status: { services: [] } },
    { health: null, status: status() },
  ];
  for (const input of cases) {
    assert.deepEqual(unreadValues(input), []);
  }
});

test("draws each case of the outgoing mail card", () => {
  const cases = [
    [
      { smarthost_enabled: false, queue: queue(18) },
      "no_smarthost",
      18,
      true,
    ],
    [{ smarthost_enabled: false, queue: null }, "no_smarthost", 0, true],
    [{ smarthost_enabled: false }, "no_smarthost", 0, true],
    [{ queue: null }, "unknown", 0, false],
    [{ queue: queue(3) }, "waiting", 3, false],
    [{ queue: queue(3, 1) }, "waiting", 3, true],
    [{}, "ready", 0, false],
    [{ smarthost_enabled: null }, "unknown", 0, false],
  ];
  for (const [overrides, state, waiting, button] of cases) {
    assert.deepEqual(outgoingCard(health(overrides)), {
      state,
      waiting,
      button,
    });
  }
  assert.equal(outgoingCard(null).state, "unknown");
});

test("raises no mail warning on good, unread or missing values", () => {
  const values = [
    mailLink(),
    mailLink({ mail_module: null, ...nothingAsked }),
    mailLink({ relay_rule_ok: null, missing_addresses: null }),
    null,
  ];
  for (const value of values) {
    assert.deepEqual(healthWarnings(health(), value), []);
  }
});

test("raises each mail warning alone and both together", () => {
  const cases = [
    [{ relay_rule_ok: false }, ["relay_rule"]],
    [{ missing_addresses: 2 }, ["addresses"]],
    [
      { relay_rule_ok: false, missing_addresses: 2 },
      ["relay_rule", "addresses"],
    ],
  ];
  for (const [overrides, names] of cases) {
    assert.deepEqual(healthWarnings(health(), mailLink(overrides)), names);
  }
});

test("orders the mail warnings among the others", () => {
  const value = health({
    has_route: false,
    web_answers: false,
    mail_module: "",
    smarthost_enabled: false,
    user_domain_found: false,
  });
  const link = mailLink({ relay_rule_ok: false, missing_addresses: 1 });
  assert.deepEqual(healthWarnings(value, link), [
    "not_published",
    "web",
    "mail_server_gone",
    "no_smarthost",
    "relay_rule",
    "addresses",
    "user_domain",
  ]);
});

test("warns about mail without health", () => {
  const link = mailLink({ relay_rule_ok: false });
  assert.deepEqual(healthWarnings(null, link), ["relay_rule"]);
});

test("warns once when the mail server is gone", () => {
  const link = mailLink({ mail_module: "", ...nothingAsked });
  assert.deepEqual(healthWarnings(health({ mail_module: "" }), link), [
    "mail_server_gone",
  ]);
});

test("draws each case of the incoming mail card", () => {
  const cases = [
    [null, "unknown", 0],
    [mailLink({ mail_module: "", ...nothingAsked }), "no_mail_server", 0],
    [
      mailLink({ relay_rule_ok: false, missing_addresses: 3 }),
      "no_relay_rule",
      3,
    ],
    [mailLink({ missing_addresses: 1 }), "missing", 1],
    [mailLink({ relay_rule_ok: null, missing_addresses: 5 }), "missing", 5],
    [mailLink(), "ready", 0],
    [mailLink({ missing_addresses: null }), "unknown", 0],
    [mailLink({ relay_rule_ok: null }), "unknown", 0],
    [mailLink({ mail_module: null, ...nothingAsked }), "unknown", 0],
  ];
  for (const [value, state, missing] of cases) {
    assert.deepEqual(incomingCard(value), { state, missing });
  }
});

test("says not checked only when a read of the mail server failed", () => {
  assert.equal(mailNotChecked(mailLink({ mail_server_read: false })), true);
  for (const value of [mailLink(), mailLink(nothingAsked), null]) {
    assert.equal(mailNotChecked(value), false);
  }
});
