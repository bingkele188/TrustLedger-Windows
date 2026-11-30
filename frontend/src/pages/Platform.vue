<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount } from "vue";
import { RefreshCw, Network, Layers, Copy } from "lucide-vue-next";
import { api, type Row, date, short, num, label } from "../api";
import { useApp } from "../context";
import Heading from "../components/Heading.vue";
import Table from "../components/Table.vue";
import Status from "../components/Status.vue";
const { notify } = useApp();
const data = ref<Row>({}),
  tab = ref("commands");
let timer: number | undefined;
const columns: Record<string, { key: string; label: string }[]> = {
  commands: [
    { key: "kind", label: "业务操作" },
    { key: "state", label: "确认状态" },
    { key: "attempts", label: "执行次数" },
    { key: "tx_hash", label: "交易哈希" },
    { key: "block_number", label: "区块" },
    { key: "error", label: "说明" },
  ],
  jobs: [
    { key: "kind", label: "任务类型" },
    { key: "state", label: "任务状态" },
    { key: "attempts", label: "尝试次数" },
    { key: "fence", label: "租约版本" },
    { key: "updated", label: "最后更新" },
    { key: "error", label: "说明" },
  ],
  events: [
    { key: "block_number", label: "区块" },
    { key: "tx_hash", label: "交易哈希" },
    { key: "log_ordinal", label: "日志序号" },
    { key: "contract_address", label: "合约地址" },
  ],
  audit: [
    { key: "action", label: "操作" },
    { key: "result", label: "结果" },
    { key: "entity", label: "关联记录" },
    { key: "created", label: "时间" },
  ],
};
async function load() {
  try {
    data.value = await api("/platform");
  } catch (e) {
    notify((e as Error).message, true);
  }
}
async function retry(row: Row) {
  try {
    await api(
      tab.value === "jobs"
        ? "/jobs/" + row.id + "/retry"
        : "/commands/" + row.id + "/reconcile",
      "POST",
    );
    notify("已安排重新处理");
    load();
  } catch (e) {
    notify((e as Error).message, true);
  }
}
async function replay() {
  try {
    await api("/events/replay", "POST");
    notify("已安排从创世区块重新回补；重复事件会自动去重");
    load();
  } catch (e) {
    notify((e as Error).message, true);
  }
}
async function copy(value: string) {
  try {
    await navigator.clipboard.writeText(value);
    notify("已复制合约地址");
  } catch {
    notify("复制失败，请手动选择地址", true);
  }
}
onMounted(() => {
  load();
  timer = window.setInterval(load, 8000);
});
onBeforeUnmount(() => clearInterval(timer));
</script>
<template>
  <Heading
    eyebrow="NETWORK & OPERATIONS"
    title="联盟链与任务"
    description="查看真实节点、交易回执、持久化任务和事件回补进度。"
    ><button class="secondary" @click="replay">重新回补事件</button
    ><button class="secondary" @click="load">
      <RefreshCw :size="17" />刷新状态
    </button></Heading
  >
  <div class="chain-overview">
    <section class="panel network-card">
      <div class="section-title">
        <h2><Network :size="21" />FISCO BCOS</h2>
        <Status :value="data.chain?.fiscoConnected ? 'ACTIVE' : 'UNKNOWN'" />
      </div>
      <div class="network-numbers">
        <div>
          <span>区块高度</span><strong>#{{ num(data.chain?.height) }}</strong>
        </div>
        <div>
          <span>共识节点</span
          ><strong>{{ data.chain?.sealers ?? "—" }}<small>/ 5</small></strong>
        </div>
        <div>
          <span>回补下一块</span
          ><strong>{{ data.cursors?.[0]?.next_block ?? "—" }}</strong>
        </div>
      </div>
      <div class="node-grid">
        <div v-for="n in data.chain?.nodes || []" :key="n.name">
          <span class="node-box" :class="{ ready: n.reachable }"
            ><Layers :size="21" /></span
          ><strong>{{ n.name }}</strong
          ><small>{{ n.port }} · {{ n.reachable ? "可达" : "离线" }}</small>
        </div>
      </div>
    </section>
    <section class="panel contracts-card">
      <header class="panel-head">
        <h2>已部署业务合约</h2>
        <span class="soft-tag">4 份</span>
      </header>
      <div
        v-for="[key, name] in [
          ['OrganizationRegistry', '组织与角色'],
          ['SoftwareIdentityRegistry', 'Fabric 身份同步镜像'],
          ['ScanEvidenceRegistry', '扫描证据与审核'],
          ['SoftwareReleaseRegistry', '签名发布与撤销'],
        ]"
        :key="key"
        class="contract"
      >
        <strong>{{ name }}</strong>
        <div>
          <code :title="data.chain?.[key]">{{
            short(data.chain?.[key], 29)
          }}</code
          ><button
            class="icon-button"
            :aria-label="'复制' + name + '地址'"
            @click="copy(data.chain[key])"
          >
            <Copy :size="15" />
          </button>
        </div>
      </div>
    </section>
  </div>
  <section class="panel network-card" style="margin-bottom: 20px">
    <div class="section-title">
      <h2><Network :size="21" />Hyperledger Fabric · 软件身份</h2>
      <Status :value="data.chain?.fabric?.connected ? 'ACTIVE' : 'UNKNOWN'" />
    </div>
    <div class="network-numbers">
      <div><span>账本区块数</span><strong>{{ num(data.chain?.fabric?.height) }}</strong></div>
      <div><span>排序节点</span><strong>{{ data.chain?.fabric?.configuredOrderers ?? '—' }}</strong></div>
      <div><span>记账组织</span><strong>2</strong></div>
    </div>
    <div class="node-grid">
      <div v-for="n in data.chain?.fabric?.orderers || []" :key="n.name">
        <span class="node-box" :class="{ ready: n.reachable }"><Layers :size="21" /></span>
        <strong>{{ n.name }}</strong><small>{{ n.port }} · {{ n.reachable ? '可达' : '离线' }}</small>
      </div>
    </div>
  </section>
  <section class="panel">
    <div class="tabs padded">
      <button
        v-for="[key, name] in [
          ['commands', '链上交易'],
          ['jobs', '后台任务'],
          ['events', '事件回补'],
          ['audit', '审计记录'],
        ]"
        :key="key"
        :class="{ selected: tab === key }"
        @click="tab = key"
      >
        {{ name }}<span>{{ data[key]?.length || 0 }}</span>
      </button>
    </div>
    <Table :rows="data[tab] || []" :columns="columns[tab]"
      ><template #cell-kind="{ row }">{{ label(row.kind) }}</template
      ><template #cell-state="{ row }"><Status :value="row.state" /></template
      ><template #cell-result="{ row }"><Status :value="row.result" /></template
      ><template #cell-tx_hash="{ row }"
        ><code :title="row.tx_hash">{{
          short(row.tx_hash, 21)
        }}</code></template
      ><template #cell-contract_address="{ row }"
        ><code :title="row.contract_address">{{
          short(row.contract_address, 24)
        }}</code></template
      ><template #cell-entity="{ row }"
        ><code :title="row.entity">{{ short(row.entity, 20) }}</code></template
      ><template #cell-updated="{ row }">{{ date(row.updated) }}</template
      ><template #cell-created="{ row }">{{ date(row.created) }}</template
      ><template #cell-error="{ row }"
        ><span class="table-note">{{ row.error || "—" }}</span></template
      ><template #actions="{ row }"
        ><button
          v-if="
            (tab === 'jobs' && row.state === 'FAILED') ||
            (tab === 'commands' && row.state === 'UNKNOWN')
          "
          class="text-button"
          @click="retry(row)"
        >
          {{ tab === "jobs" ? "重试任务" : "重新核查" }}
        </button></template
      ></Table
    >
    <p class="help padded">
      显示最近200条记录。
    </p>
  </section>
</template>
