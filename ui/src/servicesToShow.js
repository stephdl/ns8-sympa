//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

// Services the Status page lists. Before the first configuration they are
// stopped on purpose, so only failures count.
export function servicesToShow(services, configured) {
  return (services || []).filter(
    (service) => service.failed || (configured && !service.active)
  );
}
