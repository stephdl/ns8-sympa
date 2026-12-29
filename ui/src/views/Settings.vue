<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("settings.title") }}</h2>
        <div class="title-description">
          {{ $t("settings.description") }}
        </div>
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getConfiguration">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-configuration')"
          :description="error.getConfiguration"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-form
          @submit.prevent="configureModule"
          @mousedown.capture="markPointerPress"
          @focusin="keepFocusClear"
          :class="['settings-form', { 'save-failed': error.configureModule }]"
        >
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.web_access") }}</h3>
              <p>{{ $t("settings.web_access_description") }}</p>
            </div>
            <div class="section-body">
              <NsInlineNotification
                v-if="savedHost && !hasRoute"
                kind="warning"
                :title="$t('settings.no_route')"
                :description="$t('settings.no_route_description')"
                :showCloseButton="false"
                class="maxwidth"
              />
              <NsTextInput
                :label="$t('settings.host')"
                placeholder="sympa.example.org"
                v-model.trim="host"
                class="mg-bottom maxwidth"
                :invalid-message="$t(error.host)"
                :helper-text="$t('settings.host_helper')"
                :disabled="stillLoading"
                ref="host"
              />
              <div ref="letsEncryptArea">
                <NsToggle
                  value="letsEncrypt"
                  :label="
                    core.$t('apps_lets_encrypt.request_https_certificate')
                  "
                  v-model="isLetsEncryptEnabled"
                  :disabled="stillLoading"
                  class="mg-bottom"
                  ref="lets_encrypt"
                >
                  <template #tooltip>
                    <div class="mg-bottom-sm">
                      {{ core.$t("apps_lets_encrypt.lets_encrypt_tips") }}
                    </div>
                    <div class="mg-bottom-sm">
                      <cv-link @click="goTo('/settings/tls-certificates')">
                        {{
                          core.$t("apps_lets_encrypt.go_to_tls_certificates")
                        }}
                      </cv-link>
                    </div>
                  </template>
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <NsInlineNotification
                  v-if="isLetsEncryptCurrentlyEnabled && !isLetsEncryptEnabled"
                  kind="warning"
                  :title="
                    core.$t('apps_lets_encrypt.lets_encrypt_disabled_warning')
                  "
                  :description="
                    core.$t(
                      'apps_lets_encrypt.lets_encrypt_disabled_warning_description',
                      {
                        node: status.node_ui_name
                          ? status.node_ui_name
                          : status.node,
                      }
                    )
                  "
                  :showCloseButton="false"
                  class="maxwidth"
                />
                <NsInlineNotification
                  v-if="certificateError"
                  kind="error"
                  :title="
                    core.$t('apps_lets_encrypt.cannot_obtain_certificate')
                  "
                  :showCloseButton="false"
                  class="maxwidth"
                >
                  <template #description>
                    <div class="flex flex-col gap-2">
                      <div
                        v-for="(detail, index) in validationErrorDetails"
                        :key="index"
                      >
                        {{ detail }}
                      </div>
                    </div>
                  </template>
                </NsInlineNotification>
              </div>
            </div>
          </cv-tile>

          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.list_mail") }}</h3>
              <p>{{ $t("settings.list_mail_description") }}</p>
            </div>
            <div class="section-body">
              <NsInlineNotification
                v-if="configLoaded && !mailServers.length"
                kind="warning"
                :title="$t('settings.mail_missing')"
                :description="$t('settings.mail_missing_description')"
                :actionLabel="$t('settings.go_to_software_center')"
                @action="goTo('/software-center')"
                :showCloseButton="false"
                class="maxwidth"
              />
              <NsComboBox
                :key="'mail-' + optionsKey"
                v-model="mailServer"
                :title="$t('settings.mail_server')"
                :label="$t('settings.choose_mail_server')"
                :options="mailServerOptions"
                :autoFilter="true"
                :autoHighlight="true"
                :invalid-message="$t(error.mail_server)"
                :helper-text="$t('settings.mail_server_helper')"
                :disabled="stillLoading || domainLocked"
                class="mg-bottom maxwidth"
                ref="mail_server"
              />
              <NsComboBox
                :key="'list-domain-' + optionsKey + '-' + mailServer"
                v-model="listDomain"
                :title="$t('settings.list_domain')"
                :label="$t('settings.choose_list_domain')"
                :options="listDomainOptions"
                :autoFilter="true"
                :autoHighlight="true"
                :invalid-message="$t(error.list_domain)"
                :helper-text="$t('settings.list_domain_helper')"
                :disabled="stillLoading || !mailServer || domainLocked"
                class="mg-bottom maxwidth"
                ref="list_domain"
              />
              <NsInlineNotification
                v-if="domainLocked"
                kind="info"
                :title="$t('settings.domain_locked')"
                :description="
                  $t('settings.domain_locked_description', {
                    count: listsCount,
                  })
                "
                :showCloseButton="false"
                class="maxwidth"
              />
              <NsInlineNotification
                v-if="listDomainUsedBy"
                kind="warning"
                :title="$t('settings.list_domain_already_used')"
                :description="
                  $t('settings.list_domain_already_used_description', {
                    domain: listDomain,
                    instance: listDomainUsedBy,
                  })
                "
                :showCloseButton="false"
                class="maxwidth"
              />
              <NsInlineNotification
                v-if="moveError"
                kind="warning"
                :title="$t('settings.addresses_not_moved')"
                :description="moveError"
                :actionLabel="$t('settings.go_to_lists')"
                @action="goToAppPage(instanceName, 'lists')"
                :showCloseButton="false"
                class="maxwidth"
                ref="moveError"
              />
              <NsInlineNotification
                v-if="configLoaded && !smarthostEnabled"
                kind="warning"
                :title="$t('settings.smarthost_missing')"
                :description="$t('settings.smarthost_missing_description')"
                :actionLabel="$t('settings.go_to_smarthost')"
                @action="goTo('/settings/smarthost')"
                :showCloseButton="false"
                class="maxwidth"
              />
            </div>
          </cv-tile>

          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.admins_and_login") }}</h3>
              <p>{{ $t("settings.admins_and_login_description") }}</p>
            </div>
            <div class="section-body">
              <cv-text-area
                :label="$t('settings.listmasters')"
                v-model="listmastersText"
                :placeholder="$t('settings.listmasters_placeholder')"
                :helper-text="$t('settings.listmasters_helper')"
                :invalid-message="
                  $t(error.listmasters, { email: invalidEmail })
                "
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="listmasters"
              />
              <NsComboBox
                :key="'domain-' + optionsKey"
                v-model="userDomain"
                :title="$t('settings.user_domain')"
                :label="$t('settings.choose_user_domain')"
                :options="userDomainOptions"
                :autoFilter="true"
                :autoHighlight="true"
                :invalid-message="$t(error.user_domain)"
                :helper-text="$t('settings.user_domain_helper')"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="user_domain"
              />
              <NsInlineNotification
                v-if="configLoaded && !userDomains.length"
                kind="info"
                :title="$t('settings.no_user_domain')"
                :description="$t('settings.no_user_domain_description')"
                :actionLabel="$t('settings.go_to_domains')"
                @action="goTo('/domains')"
                :showCloseButton="false"
                class="maxwidth"
              />
            </div>
          </cv-tile>

          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.general") }}</h3>
            </div>
            <div class="section-body">
              <NsComboBox
                :key="'lang-' + optionsKey"
                v-model="defaultLang"
                :title="$t('settings.default_lang')"
                :label="$t('settings.choose_language')"
                :options="langOptions"
                :autoFilter="true"
                :autoHighlight="true"
                :invalid-message="$t(error.default_lang)"
                :helper-text="$t('settings.default_lang_helper')"
                :disabled="stillLoading"
                class="mg-bottom maxwidth"
                ref="default_lang"
              />
            </div>
          </cv-tile>

          <div ref="saveBar" class="save-bar">
            <p class="bx--form__helper-text save-helper">
              {{ $t("settings.save_helper") }}
            </p>
            <NsInlineNotification
              v-if="error.configureModule"
              kind="error"
              :title="$t('action.configure-module')"
              :description="error.configureModule"
              :showCloseButton="false"
              class="save-error"
            />
            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="loading.configureModule"
              :disabled="stillLoading"
              >{{ $t("settings.save") }}</NsButton
            >
          </div>
        </cv-form>
      </cv-column>
    </cv-row>
    <cv-row v-if="saved.mailModule && saved.listDomain">
      <cv-column>
        <cv-tile light class="settings-section">
          <div class="section-intro">
            <h3>{{ $t("settings.before_removing") }}</h3>
            <p>{{ $t("settings.before_removing_intro") }}</p>
          </div>
          <div class="section-body">
            <p v-if="previousMail" class="mg-bottom maxwidth">
              {{
                $t("settings.addresses_left_description", {
                  mail: previousMail,
                })
              }}
            </p>
            <p v-if="cleanupAddresses.length" class="mg-bottom maxwidth">
              {{
                $t("settings.before_removing_description", {
                  count: cleanupAddresses.length,
                  mail: saved.mailModule,
                })
              }}
            </p>
            <p
              v-else-if="cleanupLoaded && !previousMail"
              class="mg-bottom maxwidth"
            >
              {{
                $t("settings.no_address_to_remove", { mail: saved.mailModule })
              }}
            </p>
            <cv-skeleton-text
              v-else-if="!cleanupLoaded && !cleanupError"
              class="mg-bottom maxwidth"
            />
            <NsInlineNotification
              v-if="cleanupDone"
              kind="success"
              :title="$t('settings.addresses_removed')"
              :description="
                $t('settings.addresses_removed_description', {
                  count: cleanupDone,
                  mail: saved.mailModule,
                })
              "
              @close="cleanupDone = 0"
              class="maxwidth"
            />
            <NsInlineNotification
              v-if="cleanupError"
              kind="error"
              :title="$t('settings.remove_all_addresses')"
              :description="cleanupError"
              :showCloseButton="false"
              class="maxwidth"
            />
            <NsButton
              kind="danger"
              :icon="TrashCan20"
              :disabled="
                stillLoading || !cleanupLoaded || !cleanupAddresses.length
              "
              @click="showCleanup"
              >{{ $t("settings.remove_all_addresses") }}</NsButton
            >
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>
    <NsDangerDeleteModal
      :isShown="isCleanupShown"
      :name="instanceName"
      :title="$t('settings.remove_all_addresses')"
      :warning="core.$t('common.please_read_carefully')"
      :description="
        $t('settings.remove_all_addresses_description', {
          count: cleanupAddresses.length,
          mail: saved.mailModule,
          addresses: cleanupAddresses
            .map((a) => `${a.local}@${a.domain}`)
            .join(', '),
        })
      "
      :typeToConfirm="core.$t('common.type_to_confirm', { name: instanceName })"
      :loading="loading.cleanup"
      @hide="isCleanupShown = false"
      @confirmDelete="removeAllAddresses"
    />
  </cv-grid>
</template>

<script>
import to from "await-to-js";
import { mapState } from "vuex";
import {
  QueryParamService,
  UtilService,
  TaskService,
  IconService,
  PageTitleService,
} from "@nethserver/ns8-ui-lib";
import MailAddresses from "@/mixins/mailAddresses";

// Languages shipped with Sympa 6.2
const LANGS = {
  "en-US": "English",
  fr: "Français",
  it: "Italiano",
  de: "Deutsch",
  es: "Español",
  pt: "Português",
  "pt-BR": "Português (Brasil)",
  eu: "Euskara",
};

// Fields of the form, in page order
const FIELDS = [
  "host",
  "lets_encrypt",
  "mail_server",
  "list_domain",
  "listmasters",
  "user_domain",
  "default_lang",
];

// Errors of the input schema and of Traefik that have no text of their own
const HOST_FORMAT_ERRORS = [
  "host_format",
  "host_pattern",
  "host_is_not_valid_not_localhost",
];

export default {
  name: "Settings",
  mixins: [
    TaskService,
    IconService,
    UtilService,
    QueryParamService,
    PageTitleService,
    MailAddresses,
  ],
  pageTitle() {
    return this.$t("settings.title") + " - " + this.appName;
  },
  data() {
    return {
      q: {
        page: "settings",
      },
      status: {},
      certificateError: false,
      validationErrorDetails: [],
      focusHostAfterLoad: false,
      scrollToMoveError: false,
      urlCheckInterval: null,
      configLoaded: false,
      host: "",
      savedHost: "",
      hasRoute: true,
      isLetsEncryptEnabled: false,
      isLetsEncryptCurrentlyEnabled: false,
      listDomain: "",
      listmastersText: "",
      // Empty until the configuration loads, or the combo box shows the raw value
      mailServer: "",
      userDomain: "",
      defaultLang: "",
      mailServers: [],
      userDomains: [],
      smarthostEnabled: true,
      domainsInUse: {},
      listsCount: 0,
      // Saved mail server and list domain, to move the addresses after a change
      saved: { mailModule: "", listDomain: "", inbound: "" },
      moveError: "",
      // Mail server that may keep addresses after a failed move
      previousMail: "",
      isCleanupShown: false,
      cleanupAddresses: [],
      cleanupError: "",
      cleanupDone: 0,
      cleanupLoaded: false,
      optionsKey: 0,
      invalidEmail: "",
      loading: {
        getConfiguration: false,
        configureModule: false,
        getStatus: false,
        cleanup: false,
      },
      error: {
        getConfiguration: "",
        configureModule: "",
        getStatus: "",
        host: "",
        lets_encrypt: "",
        list_domain: "",
        listmasters: "",
        mail_server: "",
        user_domain: "",
        default_lang: "",
      },
    };
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
    stillLoading() {
      return (
        this.loading.getConfiguration ||
        this.loading.configureModule ||
        this.loading.getStatus
      );
    },
    mailServerOptions() {
      return this.mailServers.map((server) => ({
        name: server.uuid,
        label: server.ui_name
          ? `${server.ui_name} (${server.module_id})`
          : server.module_id,
        value: server.uuid,
      }));
    },
    userDomainOptions() {
      return [
        { name: "-", label: this.$t("settings.no_ldap_login"), value: "-" },
      ].concat(
        this.userDomains.map((domain) => ({
          name: domain,
          label: domain,
          value: domain,
        }))
      );
    },
    listDomainOptions() {
      const server = this.mailServers.find((s) => s.uuid === this.mailServer);
      // Like ns8-piler: the label tells which domains another instance serves
      return (server ? server.domains : []).map((domain) => {
        const label = this.domainsInUse[domain]
          ? this.$t("settings.domain_used_by", {
              domain,
              instance: this.domainsInUse[domain],
            })
          : domain;
        return { name: domain, label, value: domain };
      });
    },
    // Lists and subscribers are stored under the list domain: it cannot change once lists exist
    domainLocked() {
      return this.listsCount > 0 && !!this.saved.listDomain;
    },
    listDomainUsedBy() {
      return this.domainsInUse[this.listDomain] || "";
    },
    langOptions() {
      return Object.entries(LANGS).map(([value, label]) => ({
        name: value,
        label,
        value,
      }));
    },
  },
  watch: {
    mailServer() {
      // A domain of another mail server cannot be kept
      if (
        this.listDomain &&
        !this.listDomainOptions.some((opt) => opt.value === this.listDomain)
      ) {
        this.listDomain = "";
      }
    },
    async stillLoading(loading) {
      if (loading) {
        return;
      }
      // Two ticks: the combo boxes are recreated, and a disabled input takes no focus
      await this.$nextTick();
      await this.$nextTick();
      if (this.focusHostAfterLoad) {
        this.focusHostAfterLoad = false;
        this.focusElement("host");
      }
      if (this.scrollToMoveError && this.$refs.moveError) {
        this.scrollToMoveError = false;
        this.$refs.moveError.$el.scrollIntoView({ block: "center" });
      }
    },
  },
  created() {
    // Not in data: nothing shows it
    this.pointerPress = false;
    this.getConfiguration();
    this.getStatus();
  },
  beforeRouteEnter(to, from, next) {
    next((vm) => {
      vm.watchQueryData(vm);
      vm.urlCheckInterval = vm.initUrlBindingForApp(vm, vm.q.page);
    });
  },
  beforeRouteLeave(to, from, next) {
    clearInterval(this.urlCheckInterval);
    next();
  },
  methods: {
    goTo(path) {
      this.core.$router.push(path);
    },
    // The focus of a press comes in the same task as its mouse down
    markPointerPress() {
      this.pointerPress = true;
      setTimeout(() => {
        this.pointerPress = false;
      }, 0);
    },
    // The browser takes a field under the bar as visible and does not scroll to it.
    // A press must not scroll: the page would move before the release and the click would be lost
    keepFocusClear(event) {
      const field = event.target;
      const bar = this.$refs.saveBar;
      if (this.pointerPress || !bar || bar.contains(field)) {
        return;
      }
      if (
        field.getBoundingClientRect().bottom > bar.getBoundingClientRect().top
      ) {
        this.scrollClear(field);
      }
    },
    // Unlike the focus itself, this honours scroll-margin-bottom
    scrollClear(element) {
      element.scrollIntoView({ block: "nearest" });
      // Taller than the free space: keep its top in view
      if (element.getBoundingClientRect().top < 0) {
        element.scrollIntoView({ block: "start" });
      }
    },
    async showError(field) {
      // The message renders one tick after the error
      await this.$nextTick();
      await this.$nextTick();
      const component = this.$refs[field];
      if (!component) {
        return;
      }
      component.focus();
      // The list of a combo box opens on focus and covers the message
      if (component.doOpen) {
        component.doOpen(false);
      }
      this.scrollClear(
        field === "lets_encrypt" ? this.$refs.letsEncryptArea : component.$el
      );
    },
    async getStatus() {
      this.loading.getStatus = true;
      this.error.getStatus = "";
      const taskAction = "get-status";
      const eventId = this.getUuid();
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getStatusAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getStatusCompleted
      );
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getStatus = this.getErrorMessage(err);
        this.loading.getStatus = false;
      }
    },
    getStatusAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getStatus = this.$t("error.generic_error");
      this.loading.getStatus = false;
    },
    getStatusCompleted(taskContext, taskResult) {
      this.status = taskResult.output;
      this.loading.getStatus = false;
    },
    async getConfiguration() {
      this.loading.getConfiguration = true;
      this.error.getConfiguration = "";
      const taskAction = "get-configuration";
      const eventId = this.getUuid();
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getConfigurationAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getConfigurationCompleted
      );
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getConfiguration = this.getErrorMessage(err);
        this.loading.getConfiguration = false;
      }
    },
    getConfigurationAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getConfiguration = this.$t("error.generic_error");
      this.loading.getConfiguration = false;
    },
    getConfigurationCompleted(taskContext, taskResult) {
      const config = taskResult.output;
      this.mailServers = config.mail_servers;
      this.userDomains = config.user_domains;
      this.smarthostEnabled = config.smarthost_enabled;
      this.domainsInUse = config.domains_in_use || {};
      this.listsCount = config.lists_count || 0;
      const savedServer = config.mail_servers.find(
        (s) => s.uuid === config.mail_server
      );
      this.saved = {
        mailModule: savedServer ? savedServer.module_id : "",
        listDomain: config.list_domain,
        inbound: config.inbound_domain,
      };
      this.cleanupAddresses = [];
      this.cleanupError = "";
      this.cleanupDone = 0;
      this.loadCleanupAddresses();
      this.focusHostAfterLoad = !config.host;
      this.host = config.host;
      this.savedHost = config.host;
      this.hasRoute = config.has_route;
      this.isLetsEncryptEnabled = config.lets_encrypt;
      this.isLetsEncryptCurrentlyEnabled = config.lets_encrypt;
      this.listmastersText = config.listmasters.join("\n");
      // A combo box shows the raw value if it is created with one: clear it, recreate, then set
      this.mailServer = "";
      this.listDomain = "";
      this.userDomain = "";
      this.defaultLang = "";
      this.optionsKey++;
      this.$nextTick(() => {
        this.mailServer =
          config.mail_server ||
          (this.mailServers.length === 1 ? this.mailServers[0].uuid : "");
        // Set after the mail server, or its watcher clears the domain
        this.$nextTick(() => {
          this.listDomain = config.list_domain;
        });
        this.userDomain = config.host ? config.user_domain || "-" : "";
        this.defaultLang = config.default_lang || "en-US";
      });
      this.configLoaded = true;
      this.loading.getConfiguration = false;
    },
    listmasters() {
      return this.listmastersText
        .split(/[\s,;]+/)
        .map((addr) => addr.trim().toLowerCase())
        .filter((addr) => addr);
    },
    showFirstError() {
      const field = FIELDS.find(
        (name) =>
          this.error[name] || (name === "lets_encrypt" && this.certificateError)
      );
      if (field) {
        this.showError(field);
      }
    },
    validateConfigureModule() {
      this.clearErrors(this);
      this.certificateError = false;
      this.validationErrorDetails = [];
      const required = [
        ["host", this.host],
        ["mail_server", this.mailServer],
        ["list_domain", this.listDomain],
        ["listmasters", this.listmasters().length],
      ];
      let isValidationOk = true;
      for (const [field, value] of required) {
        if (!value) {
          this.error[field] = "common.required";
          isValidationOk = false;
        }
      }
      if (this.listDomainUsedBy) {
        this.error.list_domain =
          "settings.list_domain_used_by_another_instance";
        isValidationOk = false;
      }
      const emailRe = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
      const badEmail = this.listmasters().find((addr) => !emailRe.test(addr));
      if (badEmail) {
        this.error.listmasters = "settings.invalid_email";
        this.invalidEmail = badEmail;
        isValidationOk = false;
      }
      this.showFirstError();
      return isValidationOk;
    },
    configureModuleValidationFailed(validationErrors) {
      this.loading.configureModule = false;
      for (const validationError of validationErrors) {
        const { parameter, error, value, details } = validationError;
        if (error === "newcert_acme_error") {
          this.certificateError = true;
          this.validationErrorDetails = (details || "")
            .split("\n")
            .filter((detail) => detail.trim() !== "");
        } else if (HOST_FORMAT_ERRORS.includes(error)) {
          this.error.host = "settings.invalid_host";
        } else if (error === "listmasters_format") {
          this.error.listmasters = "settings.invalid_email";
          this.invalidEmail = value;
        } else if (
          FIELDS.includes(parameter) &&
          this.$te("settings." + error)
        ) {
          this.error[parameter] = "settings." + error;
        } else {
          this.error.configureModule = `${this.$t(
            "error.validation_error"
          )}: ${parameter} ${error}`;
        }
      }
      this.showFirstError();
    },
    async configureModule() {
      if (!this.validateConfigureModule()) {
        return;
      }
      this.loading.configureModule = true;
      const taskAction = "configure-module";
      const eventId = this.getUuid();
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.configureModuleAborted
      );
      this.core.$root.$once(
        `${taskAction}-validation-failed-${eventId}`,
        this.configureModuleValidationFailed
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.configureModuleCompleted
      );
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data: {
            host: this.host,
            lets_encrypt: this.isLetsEncryptEnabled,
            list_domain: this.listDomain,
            listmasters: this.listmasters(),
            mail_server: this.mailServer,
            user_domain: this.userDomain === "-" ? "" : this.userDomain,
            default_lang: this.defaultLang || "en-US",
          },
          extra: {
            title: this.$t("settings.instance_configuration", {
              instance: this.instanceName,
            }),
            description: this.$t("settings.configuring"),
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.configureModule = this.getErrorMessage(err);
        this.loading.configureModule = false;
      }
    },
    configureModuleAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.configureModule = this.$t("error.generic_error");
      this.loading.configureModule = false;
    },
    async configureModuleCompleted() {
      const before = this.saved;
      const server = this.mailServers.find((s) => s.uuid === this.mailServer);
      const after = {
        mailModule: server ? server.module_id : "",
        listDomain: this.listDomain,
      };
      if (
        before.mailModule &&
        before.listDomain &&
        (before.mailModule !== after.mailModule ||
          before.listDomain !== after.listDomain)
      ) {
        await this.moveAddresses(before, after);
        this.scrollToMoveError = !!this.moveError;
      }
      this.loading.configureModule = false;
      this.getConfiguration();
    },
    // The module cannot remove its addresses when the instance is removed
    async loadCleanupAddresses() {
      this.cleanupLoaded = false;
      if (!this.saved.mailModule || !this.saved.listDomain) {
        this.cleanupAddresses = [];
        return;
      }
      try {
        const addresses = await this.readOwnAddresses(
          this.saved.mailModule,
          this.saved.inbound
        );
        this.cleanupAddresses = addresses.sort(
          (a, b) =>
            a.domain.localeCompare(b.domain) || a.local.localeCompare(b.local)
        );
        this.cleanupLoaded = true;
      } catch (err) {
        this.cleanupAddresses = [];
        this.cleanupError = err.message;
      }
    },
    async showCleanup() {
      this.cleanupError = "";
      this.cleanupDone = 0;
      // Read again: the Lists page may have changed the addresses
      await this.loadCleanupAddresses();
      if (this.cleanupAddresses.length) {
        this.isCleanupShown = true;
      }
    },
    async removeAllAddresses() {
      this.loading.cleanup = true;
      try {
        const domains = new Set(this.cleanupAddresses.map((a) => a.domain));
        for (const domain of domains) {
          await this.withdrawAddresses(
            this.saved.mailModule,
            domain,
            this.saved.inbound,
            this.cleanupAddresses
              .filter((a) => a.domain === domain)
              .map((a) => a.local)
          );
        }
        this.cleanupDone = this.cleanupAddresses.length;
        this.isCleanupShown = false;
        await this.loadCleanupAddresses();
      } catch (err) {
        this.cleanupError = err.message;
        // Some addresses may be gone: show the ones that are left
        await this.loadCleanupAddresses();
      }
      this.loading.cleanup = false;
    },
    // The module cannot move its addresses: copy them, then remove the old ones
    async moveAddresses(before, after) {
      this.moveError = "";
      try {
        const state = await this.readMailState(
          before.mailModule,
          before.listDomain
        );
        const locals = this.sympaAddresses(state, before.inbound);
        await this.declareAddresses(
          after.mailModule,
          after.listDomain,
          before.inbound,
          locals
        );
        await this.dropAddresses(before.mailModule, before.listDomain, locals);
      } catch (err) {
        this.moveError = this.addressErrorMessage(err, after.listDomain);
        if (before.mailModule !== after.mailModule) {
          this.previousMail = this.previousMail || before.mailModule;
        }
      }
      if (this.previousMail === after.mailModule) {
        this.previousMail = "";
      }
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";
.mg-bottom {
  margin-bottom: $spacing-06;
}

.mg-bottom-sm {
  margin-bottom: $spacing-04;
}

.maxwidth {
  max-width: 38rem;
}

.settings-section {
  display: flex;
  flex-wrap: wrap;
  gap: $spacing-05 $spacing-09;
  margin-bottom: $spacing-07;
  padding: $spacing-07;
}

.settings-form {
  margin-bottom: $spacing-07;
}

.section-intro {
  flex: 1 1 15rem;
  min-width: 0;
  overflow-wrap: break-word;
  hyphens: auto;

  h3 {
    margin-bottom: $spacing-03;
  }

  p {
    margin-bottom: $spacing-03;
    color: $text-02;
  }
}

// 22rem keeps the titles on the left in a 1280px window, with the menus open
.section-body {
  flex: 999 1 22rem;
  min-width: 0;
}

// Sticky stops at its parent, so the bar is a direct child of the form
.save-bar {
  position: sticky;
  bottom: 0;
  z-index: 1;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: $spacing-05;
  padding: $spacing-05 $spacing-07;
  background-color: $ui-02;
  border-top: 1px solid $ui-03;
}

.save-helper {
  flex: 1 1 15rem;
  margin: 0;
}

.save-bar .save-error {
  flex: 1 1 20rem;
  max-width: none;
  // The notification style has a bottom margin of its own
  margin: 0;
}

// Carbon gives a notification 18rem at least: too wide for a phone
.settings-form ::v-deep .bx--inline-notification {
  min-width: 0;
}

// Without it the browser sees a field under the bar as visible and does not scroll
.settings-form ::v-deep * {
  scroll-margin-bottom: 10rem;
}

// The bar is higher on a phone while the error shows
.settings-form.save-failed ::v-deep * {
  scroll-margin-bottom: 17rem;
}

.settings-form .save-bar ::v-deep * {
  scroll-margin-bottom: 0;
}

@media (max-width: 41.98rem) {
  .settings-section,
  .save-bar {
    padding: $spacing-05;
  }
}
</style>
