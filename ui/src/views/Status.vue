<!--
  Copyright (C) 2023 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("status.title") }}</h2>
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getStatus">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-status')"
          :description="error.getStatus"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="error.listBackupRepositories">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.list-backup-repositories')"
          :description="error.listBackupRepositories"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="error.listBackups">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.list-backups')"
          :description="error.listBackups"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <!-- card grid -->
        <div
          class="card-grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 3xl:grid-cols-4"
        >
          <!-- web application -->
          <NsInfoCard
            light
            :title="$t('status.sympa_webapp')"
            :description="webDescription"
            :icon="Wikis32"
            :loading="loading.getHealth"
            class="min-height-card"
          >
            <template slot="content">
              <div class="card-rows">
                <div class="card-row">
                  <NsButton
                    v-if="host && health.has_route !== false"
                    kind="ghost"
                    :icon="Launch20"
                    @click="goToWebapp"
                  >
                    {{ $t("status.open_webapp") }}
                  </NsButton>
                  <NsButton
                    v-else-if="health"
                    kind="ghost"
                    :icon="ArrowRight20"
                    @click="goToAppPage(instanceName, 'settings')"
                  >
                    {{ $t("status.configure") }}
                  </NsButton>
                </div>
              </div>
            </template>
          </NsInfoCard>
          <!-- application -->
          <NsInfoCard
            light
            :title="status.instance || '-'"
            :description="$t('status.application')"
            :icon="Application32"
            :loading="loading.getStatus"
            class="min-height-card"
          >
            <template slot="content">
              <div class="card-rows">
                <div class="card-row">
                  <NsButton
                    kind="ghost"
                    :icon="Restart20"
                    :disabled="loading.getStatus || !status.node"
                    @click="isShownRestartModuleModal = true"
                  >
                    {{ $t("status.restart_application") }}
                  </NsButton>
                </div>
              </div>
            </template>
          </NsInfoCard>
          <!-- installation node -->
          <NsInfoCard
            light
            :title="installationNodeTitle"
            :titleTooltip="installationNodeTitleTooltip"
            :description="$t('status.installation_node')"
            :icon="Chip32"
            :loading="loading.getStatus"
            class="min-height-card"
          >
            <template slot="content">
              <div class="card-rows">
                <div class="card-row">
                  <NsButton
                    kind="ghost"
                    :icon="ArrowRight20"
                    @click="goToNodeDetails()"
                  >
                    {{ $t("status.go_to_node_details") }}
                  </NsButton>
                </div>
              </div>
            </template>
          </NsInfoCard>
          <!-- backup -->
          <NsBackupCard
            :title="core.$t('backup.title')"
            :noBackupMessage="core.$t('backup.no_backup_configured')"
            :goToBackupLabel="core.$t('backup.go_to_backup')"
            :repositoryLabel="core.$t('backup.repository')"
            :statusLabel="core.$t('common.status')"
            :statusSuccessLabel="core.$t('common.success')"
            :statusNotRunLabel="core.$t('backup.backup_has_not_run_yet')"
            :statusErrorLabel="core.$t('error.error')"
            :completedLabel="core.$t('backup.completed')"
            :durationLabel="core.$t('backup.duration')"
            :totalSizeLabel="core.$t('backup.total_size')"
            :totalFileCountLabel="core.$t('backup.total_file_count')"
            :backupDisabledLabel="core.$t('common.disabled')"
            :showMoreLabel="core.$t('common.show_more')"
            :multipleUncertainStatusLabel="
              core.$t('backup.some_backups_failed_or_are_pending')
            "
            :moduleId="instanceName"
            :moduleUiName="instanceLabel"
            :repositories="backupRepositories"
            :backups="backups"
            :loading="loading.listBackupRepositories || loading.listBackups"
            :coreContext="core"
            light
          />
          <!-- system logs -->
          <NsSystemLogsCard
            :title="core.$t('system_logs.card_title')"
            :description="
              core.$t('system_logs.card_description', {
                name: instanceLabel || instanceName,
              })
            "
            :buttonLabel="core.$t('system_logs.card_button_label')"
            :router="core.$router"
            context="module"
            :moduleId="instanceName"
            light
          />
        </div>
      </cv-column>
    </cv-row>
    <template v-if="configured">
      <!-- sympa health -->
      <cv-row>
        <cv-column class="page-subtitle">
          <h4>{{ $t("status.sympa_health") }}</h4>
        </cv-column>
      </cv-row>
      <cv-row v-if="error.getHealth">
        <cv-column>
          <NsInlineNotification
            kind="error"
            :title="$t('action.get-health')"
            :description="error.getHealth"
            :showCloseButton="false"
          />
        </cv-column>
      </cv-row>
      <cv-row v-if="error.getMailLink">
        <cv-column>
          <NsInlineNotification
            kind="error"
            :title="$t('action.get-mail-link')"
            :description="error.getMailLink"
            :showCloseButton="false"
          />
        </cv-column>
      </cv-row>
      <cv-row v-if="unreadList.length">
        <cv-column>
          <NsInlineNotification
            kind="error"
            :title="$t('status.not_read_title')"
            :description="
              $t('status.not_read_description', {
                values: unreadList.join(', '),
              })
            "
            :actionLabel="core.$t('system_logs.card_button_label')"
            @action="goToLogs"
            :showCloseButton="false"
          />
        </cv-column>
      </cv-row>
      <cv-row v-if="warnings.length">
        <cv-column>
          <NsInlineNotification
            v-for="warning in warnings"
            :key="warning.name"
            kind="warning"
            :title="warning.title"
            :description="warning.description"
            :actionLabel="warning.actionLabel"
            @action="warning.action"
            :showCloseButton="false"
          />
        </cv-column>
      </cv-row>
      <cv-row v-if="notChecked">
        <cv-column>
          <NsInlineNotification
            kind="info"
            :title="$t('status.mail_not_checked')"
            :description="
              $t('status.mail_not_checked_description', {
                mail: mailLink.mail_module,
              })
            "
            :showCloseButton="false"
          />
        </cv-column>
      </cv-row>
      <cv-row>
        <cv-column>
          <div
            class="card-grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 3xl:grid-cols-4"
          >
            <!-- mailing lists -->
            <NsInfoCard
              light
              :title="lists ? String(lists.total) : '-'"
              :description="$tc('status.lists', lists ? lists.total : 2)"
              :icon="List32"
              :loading="loading.getHealth"
              class="min-height-card"
            >
              <template slot="content">
                <div class="card-rows">
                  <div v-if="lists" class="card-row subscriptions">
                    {{ $tc("status.subscriptions", lists.subscriptions) }}
                  </div>
                  <div class="card-row">
                    <NsButton
                      kind="ghost"
                      :icon="ArrowRight20"
                      @click="goToAppPage(instanceName, 'lists')"
                    >
                      {{ $t("settings.go_to_lists") }}
                    </NsButton>
                  </div>
                </div>
              </template>
            </NsInfoCard>
            <!-- incoming mail -->
            <NsInfoCard
              light
              :title="incomingTitle"
              :description="incomingDescription"
              :icon="Email32"
              :loading="loading.getMailLink"
              class="min-height-card incoming-mail"
            >
              <template slot="content">
                <div class="card-rows">
                  <div class="card-row">
                    <NsButton
                      kind="ghost"
                      :icon="ArrowRight20"
                      @click="goToAppPage(instanceName, 'lists')"
                    >
                      {{ $t("settings.go_to_lists") }}
                    </NsButton>
                  </div>
                </div>
              </template>
            </NsInfoCard>
            <!-- outgoing mail -->
            <NsInfoCard
              light
              :title="outgoingTitle"
              :description="outgoingDescription"
              :icon="Send32"
              :loading="loading.getHealth"
              class="min-height-card"
            >
              <template slot="content">
                <!-- NsInfoCard ignores a slot that is empty on its first render -->
                <div class="card-rows">
                  <div v-if="outgoing.button" class="card-row">
                    <NsButton
                      kind="ghost"
                      :icon="ArrowRight20"
                      @click="goToSmarthost"
                    >
                      {{ $t("settings.go_to_smarthost") }}
                    </NsButton>
                  </div>
                </div>
              </template>
            </NsInfoCard>
          </div>
        </cv-column>
      </cv-row>
    </template>
    <template v-if="!error.getStatus">
      <!-- services -->
      <cv-row>
        <cv-column class="page-subtitle">
          <h4>{{ $tc("status.services", 2) }}</h4>
        </cv-column>
      </cv-row>
      <cv-row v-if="!loading.getStatus && configured !== null">
        <cv-column v-if="!status.services.length">
          <cv-tile light>
            <NsEmptyState :title="$t('status.no_services')"> </NsEmptyState>
          </cv-tile>
        </cv-column>
        <cv-column v-else-if="!servicesList.length && !configured">
          <cv-tile light>
            <NsEmptyState :title="$t('status.not_configured')"> </NsEmptyState>
          </cv-tile>
        </cv-column>
        <cv-column v-else-if="!servicesList.length">
          <cv-tile light>
            <NsEmptyState :title="$t('status.all_services_running')">
              <template #pictogram>
                <CircleCheckPictogram />
              </template>
            </NsEmptyState>
          </cv-tile>
        </cv-column>
        <cv-column v-else>
          <div
            class="card-grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 3xl:grid-cols-4"
          >
            <NsSystemdServiceCard
              v-for="service in servicesList"
              :key="service.name"
              light
              class="min-height-card"
              :class="{ 'hide-enabled-tag': service.name !== 'sympa' }"
              :serviceName="service.name"
              :active="service.active"
              :failed="service.failed"
              :enabled="service.enabled"
              :icon="Cube32"
              :failedLabel="$t('status.service_failed')"
              :inactiveLabel="$t('status.service_inactive')"
              :enabledLabel="$t('status.service_enabled')"
              :disaledLabel="$t('status.service_disabled')"
            />
          </div>
        </cv-column>
      </cv-row>
      <cv-row v-else>
        <cv-column :md="4" :max="4">
          <cv-tile light>
            <cv-skeleton-text
              :paragraph="true"
              :line-count="4"
            ></cv-skeleton-text>
          </cv-tile>
        </cv-column>
      </cv-row>
      <!-- images -->
      <cv-row>
        <cv-column class="page-subtitle">
          <h4>{{ $tc("status.app_images", 2) }}</h4>
        </cv-column>
      </cv-row>
      <cv-row>
        <cv-column>
          <cv-tile light>
            <div v-if="!loading.getStatus">
              <NsEmptyState
                v-if="!status.images.length"
                :title="$t('status.no_images')"
              >
              </NsEmptyState>
              <NsDataTable
                v-else
                :allRows="status.images"
                :columns="i18nImagesTableColumns"
                :rawColumns="imagesTableColumns"
                :sortable="true"
                :pageSizes="[5, 10, 25, 50, 100]"
                :overflow-menu="false"
                isSearchable
                :searchPlaceholder="$t('status.search_images')"
                :searchClearLabel="core.$t('common.clear_search')"
                :noSearchResultsLabel="core.$t('common.no_search_results')"
                :noSearchResultsDescription="
                  core.$t('common.no_search_results_description')
                "
                :itemsPerPageLabel="core.$t('pagination.items_per_page')"
                :rangeOfTotalItemsLabel="
                  core.$t('pagination.range_of_total_items')
                "
                :ofTotalPagesLabel="core.$t('pagination.of_total_pages')"
                :backwardText="core.$t('pagination.previous_page')"
                :forwardText="core.$t('pagination.next_page')"
                :pageNumberLabel="core.$t('pagination.page_number')"
                @updatePage="imagesTablePage = $event"
              >
                <template slot="data">
                  <cv-data-table-row
                    v-for="(row, rowIndex) in imagesTablePage"
                    :key="`${rowIndex}`"
                    :value="`${rowIndex}`"
                  >
                    <cv-data-table-cell>
                      <span>
                        {{ row.name }}
                      </span>
                    </cv-data-table-cell>
                    <cv-data-table-cell>
                      <span>{{ row.size }}</span>
                    </cv-data-table-cell>
                    <cv-data-table-cell>
                      <span>{{ row.created }}</span>
                    </cv-data-table-cell>
                  </cv-data-table-row>
                </template>
              </NsDataTable>
            </div>
            <cv-skeleton-text
              v-else
              :paragraph="true"
              :line-count="5"
            ></cv-skeleton-text>
          </cv-tile>
        </cv-column>
      </cv-row>
      <!-- volumes -->
      <cv-row>
        <cv-column class="page-subtitle">
          <h4>{{ $tc("status.app_volumes", 2) }}</h4>
        </cv-column>
      </cv-row>
      <cv-row>
        <cv-column>
          <cv-tile light>
            <div v-if="!loading.getStatus">
              <NsEmptyState
                v-if="!status.volumes.length"
                :title="$t('status.no_volumes')"
              >
              </NsEmptyState>
              <NsDataTable
                v-else
                :allRows="status.volumes"
                :columns="i18nVolumesTableColumns"
                :rawColumns="volumesTableColumns"
                :sortable="true"
                :pageSizes="[5, 10, 25, 50, 100]"
                :overflow-menu="false"
                isSearchable
                :searchPlaceholder="$t('status.search_volumes')"
                :searchClearLabel="core.$t('common.clear_search')"
                :noSearchResultsLabel="core.$t('common.no_search_results')"
                :noSearchResultsDescription="
                  core.$t('common.no_search_results_description')
                "
                :itemsPerPageLabel="core.$t('pagination.items_per_page')"
                :rangeOfTotalItemsLabel="
                  core.$t('pagination.range_of_total_items')
                "
                :ofTotalPagesLabel="core.$t('pagination.of_total_pages')"
                :backwardText="core.$t('pagination.previous_page')"
                :forwardText="core.$t('pagination.next_page')"
                :pageNumberLabel="core.$t('pagination.page_number')"
                @updatePage="volumesTablePage = $event"
              >
                <template slot="data">
                  <cv-data-table-row
                    v-for="(row, rowIndex) in volumesTablePage"
                    :key="`${rowIndex}`"
                    :value="`${rowIndex}`"
                  >
                    <cv-data-table-cell>
                      <span>
                        {{ row.name }}
                      </span>
                    </cv-data-table-cell>
                    <cv-data-table-cell>
                      <span>{{ row.mount }}</span>
                    </cv-data-table-cell>
                    <cv-data-table-cell>
                      <span>{{ row.created }}</span>
                    </cv-data-table-cell>
                  </cv-data-table-row>
                </template>
              </NsDataTable>
            </div>
            <cv-skeleton-text
              v-else
              :paragraph="true"
              :line-count="10"
            ></cv-skeleton-text>
          </cv-tile>
        </cv-column>
      </cv-row>
    </template>
    <RestartModuleModal
      :visible="isShownRestartModuleModal"
      :node="status.node"
      @hide="isShownRestartModuleModal = false"
      @restarted="loadStatus"
    />
  </cv-grid>
</template>

<script>
import to from "await-to-js";
import { mapState } from "vuex";
import {
  QueryParamService,
  TaskService,
  IconService,
  UtilService,
  PageTitleService,
} from "@nethserver/ns8-ui-lib";
import RestartModuleModal from "@/components/RestartModuleModal.vue";
import { servicesToShow } from "@/servicesToShow";
import {
  healthWarnings,
  incomingCard,
  isConfigured,
  mailNotChecked,
  outgoingCard,
  unreadValues,
} from "@/health";
import moduleTask from "@/mixins/moduleTask";
import Restart20 from "@carbon/icons-vue/es/restart/20";
import List32 from "@carbon/icons-vue/es/list/32";
import Send32 from "@carbon/icons-vue/es/send/32";
import Email32 from "@carbon/icons-vue/es/email/32";

// Names of the values get-health could not read
const UNREAD_LABELS = {
  web: "status.sympa_webapp",
  lists: "status.lists",
  queue: "status.outgoing_mail",
  route: "status.web_route",
  smarthost: "status.smarthost",
  mail_server: "settings.mail_server",
  user_domain: "settings.user_domain",
};

export default {
  name: "Status",
  components: { RestartModuleModal },
  mixins: [
    TaskService,
    QueryParamService,
    IconService,
    UtilService,
    PageTitleService,
    moduleTask,
  ],
  pageTitle() {
    return this.$t("status.title") + " - " + this.appName;
  },
  data() {
    return {
      q: {
        page: "status",
      },
      urlCheckInterval: null,
      isRedirectChecked: false,
      redirectTimeout: 0,
      health: null,
      mailLink: null,
      status: {
        instance: "",
        services: [],
        images: [],
        volumes: [],
      },
      backupRepositories: [],
      backups: [],
      Restart20,
      List32,
      Send32,
      Email32,
      isShownRestartModuleModal: false,
      imagesTablePage: [],
      imagesTableColumns: ["name", "size", "created"],
      volumesTablePage: [],
      volumesTableColumns: ["name", "mount", "created"],
      loading: {
        getHealth: false,
        getMailLink: false,
        getStatus: false,
        listBackupRepositories: false,
        listBackups: false,
      },
      error: {
        getHealth: "",
        getMailLink: "",
        getStatus: "",
        listBackupRepositories: "",
        listBackups: "",
      },
    };
  },
  computed: {
    ...mapState(["instanceName", "instanceLabel", "core", "appName"]),
    installationNodeTitle() {
      if (this.status && this.status.node) {
        if (this.status.node_ui_name) {
          return this.status.node_ui_name;
        } else {
          return this.$t("status.node") + " " + this.status.node;
        }
      } else {
        return "-";
      }
    },
    installationNodeTitleTooltip() {
      if (this.status && this.status.node_ui_name) {
        return this.$t("status.node") + " " + this.status.node;
      } else {
        return "";
      }
    },
    i18nImagesTableColumns() {
      return this.i18nColumns(this.imagesTableColumns);
    },
    i18nVolumesTableColumns() {
      return this.i18nColumns(this.volumesTableColumns);
    },
    configured() {
      return isConfigured({
        health: this.health,
        healthFailed: !!this.error.getHealth,
        status: this.status,
        statusFailed: !!this.error.getStatus,
      });
    },
    servicesList() {
      return servicesToShow(this.status.services, this.configured);
    },
    host() {
      return this.health ? this.health.host : "";
    },
    webDescription() {
      if (!this.health) {
        return "-";
      }
      return this.host || this.$t("status.not_configured");
    },
    lists() {
      return this.health && this.health.lists;
    },
    warnings() {
      return healthWarnings(this.health, this.mailLink).map((name) => ({
        name,
        ...this.warningContent(name),
      }));
    },
    unreadList() {
      return unreadValues({
        health: this.health,
        status: this.status,
        statusFailed: !!this.error.getStatus,
      }).map((name) =>
        // $tc picks the plural of "Mailing lists"
        this.$tc(UNREAD_LABELS[name], 2)
      );
    },
    notChecked() {
      return mailNotChecked(this.mailLink);
    },
    incoming() {
      return incomingCard(this.mailLink);
    },
    incomingTitle() {
      switch (this.incoming.state) {
        case "no_mail_server":
          return this.$t("status.incoming_no_mail_server");
        case "no_relay_rule":
          return this.$t("status.incoming_no_relay_rule");
        case "missing":
          return this.$tc(
            "status.incoming_addresses_missing",
            this.incoming.missing
          );
        case "ready":
          return this.$t("status.incoming_ready");
        default:
          return "-";
      }
    },
    incomingDescription() {
      const domain = this.health && this.health.list_domain;

      if (domain && ["ready", "missing"].includes(this.incoming.state)) {
        return this.$t("status.incoming_description", {
          mail: this.mailLink.mail_module,
          domain,
        });
      }
      return this.$t("status.incoming_mail");
    },
    outgoing() {
      return outgoingCard(this.health);
    },
    outgoingTitle() {
      switch (this.outgoing.state) {
        case "no_smarthost":
          return this.$t("status.outgoing_no_smarthost");
        case "waiting":
          return String(this.outgoing.waiting);
        case "ready":
          return this.$t("status.outgoing_ready");
        default:
          return "-";
      }
    },
    outgoingDescription() {
      const { state, waiting } = this.outgoing;

      if (state === "waiting") {
        return this.$tc("status.outgoing_waiting", waiting);
      }
      if (state === "no_smarthost" && waiting > 0) {
        return this.$tc("status.outgoing_waiting_count", waiting);
      }
      if (state === "ready") {
        return this.$t("status.outgoing_description");
      }
      return this.$t("status.outgoing_mail");
    },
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
  mounted() {
    this.redirectTimeout = setTimeout(
      () => (this.isRedirectChecked = true),
      200
    );
  },
  beforeUnmount() {
    clearTimeout(this.redirectTimeout);
  },
  created() {
    this.loadStatus();
    this.listBackupRepositories();
  },
  methods: {
    goToWebapp() {
      window.open(`https://${this.host}/sympa`, "_blank");
    },
    loadStatus() {
      this.getHealth();
      this.getMailLink();
      this.getStatus();
    },
    async getHealth() {
      this.loading.getHealth = true;
      this.error.getHealth = "";

      try {
        this.health = await this.moduleTask(this.instanceName, "get-health");
      } catch (err) {
        console.error("get-health failed", err);
        this.error.getHealth = err.message;
      }
      this.loading.getHealth = false;
    },
    async getMailLink() {
      this.loading.getMailLink = true;
      this.error.getMailLink = "";

      try {
        this.mailLink = await this.moduleTask(
          this.instanceName,
          "get-mail-link"
        );
      } catch (err) {
        console.error("get-mail-link failed", err);
        this.error.getMailLink = err.message;
      }
      this.loading.getMailLink = false;
    },
    warningContent(name) {
      const settings = {
        actionLabel: this.$t("status.go_to_settings"),
        action: () => this.goToAppPage(this.instanceName, "settings"),
      };
      const smarthost = {
        actionLabel: this.$t("settings.go_to_smarthost"),
        action: this.goToSmarthost,
      };

      switch (name) {
        case "not_published":
          return {
            title: this.$t("settings.no_route"),
            description: this.$t("settings.no_route_description"),
            ...settings,
          };
        case "web":
          return {
            title: this.$t("status.warning_web_title"),
            description: this.$t("status.warning_web_description"),
            actionLabel: this.core.$t("system_logs.card_button_label"),
            action: this.goToLogs,
          };
        case "mail_server_gone":
          return {
            title: this.$t("status.warning_mail_server_gone_title"),
            description: this.$t("status.warning_mail_server_gone_description"),
            ...settings,
          };
        case "no_smarthost":
          return {
            title: this.$t("settings.smarthost_missing"),
            description: this.$t("settings.smarthost_missing_description"),
            ...smarthost,
          };
        case "relay_rule":
          return {
            title: this.$t("status.warning_relay_rule_title"),
            description: this.$t("status.warning_relay_rule_description", {
              mail: this.mailLink.mail_module,
            }),
            ...settings,
          };
        case "addresses":
          return {
            title: this.$t("status.warning_addresses_title"),
            description: this.$tc(
              "status.warning_addresses_description",
              this.mailLink.missing_addresses,
              { mail: this.mailLink.mail_module }
            ),
            actionLabel: this.$t("settings.go_to_lists"),
            action: () => this.goToAppPage(this.instanceName, "lists"),
          };
        case "user_domain":
          return {
            title: this.$t("status.warning_user_domain_title"),
            description: this.$t("status.warning_user_domain_description", {
              domain: this.health.user_domain,
            }),
            ...settings,
          };
        case "stuck":
          return {
            title: this.$t("status.warning_stuck_title"),
            description: this.stuckDescription(),
            ...smarthost,
          };
      }
    },
    stuckDescription() {
      const { stuck, stuck_reason: reason } = this.health.queue;
      const count = this.$tc("status.warning_stuck_description", stuck);

      // Apart from $tc, which would cut a reason holding a "|"
      return reason
        ? `${count} ${this.$t("status.warning_stuck_reason", { reason })}`
        : count;
    },
    goToSmarthost() {
      this.core.$router.push("/settings/smarthost");
    },
    goToLogs() {
      this.core.$router.push(
        `/system-logs?context=module&selectedAppId=${this.instanceName}`
      );
    },
    i18nColumns(cols) {
      return cols.map((col) => this.$t(`status.${col}`));
    },
    async getStatus() {
      this.loading.getStatus = true;
      this.error.getStatus = "";
      const taskAction = "get-status";
      const eventId = this.getUuid();

      // register to task error
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getStatusAborted
      );

      // register to task completion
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
        return;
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
    async listBackupRepositories() {
      this.loading.listBackupRepositories = true;
      this.error.listBackupRepositories = "";
      const taskAction = "list-backup-repositories";
      const eventId = this.getUuid();

      // register to task error
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.listBackupRepositoriesAborted
      );

      // register to task completion
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.listBackupRepositoriesCompleted
      );

      const res = await to(
        this.createClusterTaskForApp({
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
        this.error.listBackupRepositories = this.getErrorMessage(err);
        this.loading.listBackupRepositories = false;
        return;
      }
    },
    listBackupRepositoriesAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.listBackupRepositories = this.$t("error.generic_error");
      this.loading.listBackupRepositories = false;
    },
    listBackupRepositoriesCompleted(taskContext, taskResult) {
      let backupRepositories = taskResult.output.repositories.sort(
        this.sortByProperty("name")
      );
      this.backupRepositories = backupRepositories;
      this.loading.listBackupRepositories = false;
      this.listBackups();
    },
    async listBackups() {
      this.loading.listBackups = true;
      this.error.listBackups = "";
      const taskAction = "list-backups";
      const eventId = this.getUuid();

      // register to task error
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.listBackupsAborted
      );

      // register to task completion
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.listBackupsCompleted
      );

      const res = await to(
        this.createClusterTaskForApp({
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
        this.error.listBackups = this.getErrorMessage(err);
        this.loading.listBackups = false;
        return;
      }
    },
    listBackupsAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.listBackups = this.$t("error.generic_error");
      this.loading.listBackups = false;
    },
    listBackupsCompleted(taskContext, taskResult) {
      let backups = taskResult.output.backups;
      backups.sort(this.sortByProperty("name"));

      // get repository name
      for (const backup of backups) {
        const repo = this.backupRepositories.find(
          (r) => r.id == backup.repository
        );

        if (repo) {
          backup.repoName = repo.name;
        }
      }
      this.backups = backups;
      this.loading.listBackups = false;
    },
    goToNodeDetails() {
      if (this.status && this.status.node) {
        this.core.$router.push(`/nodes/${this.status.node}`);
      }
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";

.subscriptions {
  text-align: center;
}

// The only long description of the cards: NsInfoCard wraps it left and tight
.incoming-mail ::v-deep .description {
  text-align: center;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.break-word {
  word-wrap: break-word;
  max-width: 30vw;
}

// Only sympa.service is enabled: the card has no prop to hide the last tag
.hide-enabled-tag ::v-deep .stats .bx--tag:last-child {
  display: none;
}
</style>
