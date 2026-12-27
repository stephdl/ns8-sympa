//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

export default {
  methods: {
    // Run an action of any module and resolve with its output
    moduleTask(moduleId, action, data = {}, title = "") {
      return new Promise((resolve, reject) => {
        const eventId = this.getUuid();
        const handlers = {
          completed: (ctx, result) => resolve(result.output),
          aborted: () => reject(new Error(this.$t("error.generic_error"))),
          "validation-failed": (errors) =>
            reject(
              Object.assign(new Error(action), { action, validation: errors })
            ),
        };
        // Only one event fires: drop the other listeners with it
        const off = () => {
          for (const [name, handler] of Object.entries(handlers)) {
            this.core.$root.$off(`${action}-${name}-${eventId}`, handler);
          }
        };
        for (const [name, handler] of Object.entries(handlers)) {
          handlers[name] = (...args) => {
            off();
            handler(...args);
          };
          this.core.$root.$on(`${action}-${name}-${eventId}`, handlers[name]);
        }
        this.createModuleTaskForApp(moduleId, {
          action,
          data,
          extra: {
            title: title || this.$t("action." + action),
            isNotificationHidden: !title,
            eventId,
          },
        }).catch((err) => {
          off();
          reject(new Error(this.getErrorMessage(err)));
        });
      });
    },
  },
};
