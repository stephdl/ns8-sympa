//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

import assert from "node:assert/strict";
import test from "node:test";
import { servicesToShow } from "../../../ui/src/servicesToShow.js";

const NAMES = [
  "sympa",
  "sympa-app",
  "postfix-app",
  "postgresql-app",
  "wwsympa-app",
];

function services(overrides = {}) {
  return NAMES.map((name) => ({
    name,
    active: true,
    failed: false,
    ...overrides[name],
  }));
}

const names = (list) => list.map((service) => service.name);
const allStopped = services(
  Object.fromEntries(NAMES.map((name) => [name, { active: false }]))
);

test("shows a looping service, neither active nor failed", () => {
  const list = services({ "postfix-app": { active: false } });
  assert.deepEqual(names(servicesToShow(list, true)), ["postfix-app"]);
});

test("shows the five stopped services, sympa included", () => {
  assert.deepEqual(names(servicesToShow(allStopped, true)), NAMES);
});

test("shows nothing when all are active", () => {
  assert.deepEqual(servicesToShow(services(), true), []);
});

test("shows a failed service", () => {
  const list = services({ sympa: { active: false, failed: true } });
  assert.deepEqual(names(servicesToShow(list, true)), ["sympa"]);
});

test("shows nothing before the first configuration", () => {
  assert.deepEqual(servicesToShow(allStopped, false), []);
});

test("shows a failed service before the first configuration", () => {
  const list = services({ sympa: { active: false, failed: true } });
  assert.deepEqual(names(servicesToShow(list, false)), ["sympa"]);
});

test("accepts a missing or empty list", () => {
  for (const list of [undefined, null, []]) {
    assert.deepEqual(servicesToShow(list, true), []);
  }
});
