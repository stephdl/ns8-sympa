//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

// Display rules of the Status page: they return keys and numbers, never texts.

// true, false, or null while nothing tells
export function isConfigured({ health, healthFailed, status, statusFailed }) {
  if (health) {
    return !!health.host;
  }
  const services = (!statusFailed && status && status.services) || [];
  // Only a configuration enables sympa.service
  if (services.some((service) => service.enabled || service.active)) {
    return true;
  }
  // Better show stopped services than hide them
  return healthFailed ? true : null;
}

// In the order of the page. An unread value (null) never warns.
export function healthWarnings(health) {
  if (!health) {
    return [];
  }
  const noSmarthost = health.smarthost_enabled === false;
  const stuck = !!health.queue && health.queue.stuck > 0;
  return [
    ["not_published", health.has_route === false],
    ["web", health.web_answers === false],
    ["mail_server_gone", health.mail_module === ""],
    ["no_smarthost", noSmarthost],
    ["user_domain", health.user_domain_found === false],
    ["stuck", stuck && !noSmarthost],
  ]
    .filter(([, shown]) => shown)
    .map(([name]) => name);
}

// Values that are null although the services that give them run
export function unreadValues({ health, status, statusFailed }) {
  const services = (!statusFailed && status && status.services) || [];
  if (!health || !services.length) {
    return [];
  }
  const active = (name) =>
    services.some((service) => service.name === name && service.active);
  const allActive = services.every((service) => service.active);
  return [
    ["web", health.web_answers === null && active("wwsympa-app")],
    ["lists", health.lists === null && active("postgresql-app")],
    ["queue", health.queue === null && active("postfix-app")],
    ["route", health.has_route === null && allActive],
    ["smarthost", health.smarthost_enabled === null && allActive],
    ["mail_server", health.mail_module === null && allActive],
    [
      "user_domain",
      health.user_domain_found === null && !!health.user_domain && allActive,
    ],
  ]
    .filter(([, unread]) => unread)
    .map(([name]) => name);
}

// State of the outgoing mail card, with its number and its button
export function outgoingCard(health) {
  const queue = health && health.queue;
  const waiting = queue ? queue.waiting : 0;
  if (health && health.smarthost_enabled === false) {
    return { state: "no_smarthost", waiting, button: true };
  }
  if (!queue) {
    return { state: "unknown", waiting, button: false };
  }
  if (waiting > 0) {
    return { state: "waiting", waiting, button: queue.stuck > 0 };
  }
  const state = health.smarthost_enabled ? "ready" : "unknown";
  return { state, waiting, button: false };
}
