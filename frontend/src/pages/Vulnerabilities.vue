<script setup lang="ts">
import { ref, onMounted } from "vue";
import { Search, RefreshCw, Database, Bug, ShieldAlert } from "lucide-vue-next";
import { api, type Row, num, date, short } from "../api";
import { useApp } from "../context";
import Heading from "../components/Heading.vue";
import Table from "../components/Table.vue";
import Modal from "../components/Modal.vue";
import Status from "../components/Status.vue";
const { user, notify, refresh } = useApp();
const status = ref<Row>({}),
  rows = ref<Row[]>([]),
  q = ref(""),
  severity = ref(""),
  page = ref(1),
  detail = ref<Row | null>(null),
  loading = ref(false);
async function load() {
  loading.value = true;
  try {
    status.value = await api("/vulnerabilities/status");
    if (status.value.active)
      rows.value = await api(
        "/vulnerabilities?q=" +
          encodeURIComponent(q.value.toUpperCase()) +
          "&severity=" +
          severity.value +
          "&page=" +
          page.value +
          "&size=30",
      );
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    loading.value = false;
  }
}
async function sync() {
  try {
    await api("/vulnerabilities/sync", "POST");
    notify("漏洞库同步已排队，已有分析继续使用原快照");
    load();
  } catch (e) {
    notify((e as Error).message, true);
  }
}
async function open(row: Row) {
  try {
    detail.value = await api(
      "/vulnerabilities/detail?source=" +
        encodeURIComponent(row.source) +
        "&id=" +
        encodeURIComponent(row.vulnerability_id),
    );
  } catch (e) {
    notify((e as Error).message, true);
  }
}
onMounted(load);
</script>
<template>
  <Heading
    eyebrow="VULNERABILITY INTELLIGENCE"
    title="漏洞情报"
    description="保留来源、适用变体与快照摘要，让每次分析有据可查。"
    ><button
      v-if="user?.role === 'ADMIN'"
      class="secondary"
      :disabled="status.updating"
      @click="sync"
    >
      <RefreshCw :size="17" />{{ status.updating ? "正在同步…" : "同步漏洞库" }}
    </button></Heading
  >
  <div class="metrics three">
    <article class="metric">
      <div><span>不同 CVE 编号</span><Bug :size="19" /></div>
      <strong>{{ num(status.active?.cve_count) }}</strong
      ><small>按标准 CVE 格式严格去重</small>
    </article>
    <article class="metric">
      <div><span>来源与编号条目</span><Database :size="19" /></div>
      <strong>{{ num(status.active?.record_count) }}</strong
      ><small>相同编号的来源和变体分别保留</small>
    </article>
    <article class="metric">
      <div><span>当前快照</span><ShieldAlert :size="19" /></div>
      <strong class="metric-date">{{
        status.active?.built
          ? new Date(status.active.built).toLocaleDateString("zh-CN")
          : "准备中"
      }}</strong
      ><small>每24小时自动检查更新</small>
    </article>
  </div>
  <div class="notice subtle">
    目录严重程度取已识别变体中的最高等级，仅用于筛选。软件是否受影响，应以对应版本的扫描报告为准；未知评分不表示安全。
  </div>
  <section class="panel">
    <div class="toolbar">
      <form
        class="search"
        @submit.prevent="
          page = 1;
          load();
        "
      >
        <Search :size="18" /><input
          v-model="q"
          aria-label="搜索漏洞编号"
          placeholder="按编号前缀搜索，如 CVE-2021-44228"
        /><button type="submit">搜索</button>
      </form>
      <select
        v-model="severity"
        aria-label="严重程度筛选"
        @change="
          page = 1;
          load();
        "
      >
        <option value="">全部严重程度</option>
        <option
          v-for="[key, name] in [
            ['CRITICAL', '严重'],
            ['HIGH', '高危'],
            ['MEDIUM', '中危'],
            ['LOW', '低危'],
            ['NEGLIGIBLE', '可忽略'],
            ['UNKNOWN', '未知'],
          ]"
          :key="key"
          :value="key"
        >
          {{ name }}
        </option></select
      ><button class="icon-button" aria-label="刷新漏洞目录" @click="load">
        <RefreshCw :size="18" :class="{ spin: loading }" />
      </button>
    </div>
    <Table
      :rows="rows"
      :columns="[
        { key: 'vulnerability_id', label: '漏洞编号' },
        { key: 'source', label: '数据来源' },
        { key: 'severity', label: '展示等级' },
        { key: 'description', label: '说明' },
      ]"
      empty="没有匹配的漏洞条目"
      ><template #cell-vulnerability_id="{ row }"
        ><button class="name-link mono" @click="open(row)">
          {{ row.vulnerability_id }}
        </button></template
      ><template #cell-severity="{ row }"
        ><span class="severity" :class="row.severity.toLowerCase()">{{
          row.severity
        }}</span></template
      ><template #cell-description="{ row }"
        ><span class="truncate-description" :title="row.description">{{
          row.description
        }}</span></template
      ><template #actions="{ row }"
        ><button class="text-button" @click="open(row)">
          查看变体
        </button></template
      ></Table
    >
    <div class="pagination">
      <button
        class="secondary small"
        :disabled="page === 1 || loading"
        @click="
          page--;
          load();
        "
      >
        上一页</button
      ><span>第 {{ page }} 页</span
      ><button
        class="secondary small"
        :disabled="rows.length < 30 || loading"
        @click="
          page++;
          load();
        "
      >
        下一页
      </button>
    </div>
  </section>
  <section class="panel snapshot-list">
    <header class="panel-head">
      <div>
        <h2>快照历史</h2>
        <p>旧快照保留，历史分析可重复核对。</p>
      </div>
    </header>
    <Table
      :rows="status.snapshots || []"
      :columns="[
        { key: 'built', label: '构建时间' },
        { key: 'digest', label: '数据库摘要' },
        { key: 'cve_count', label: 'CVE 数量' },
        { key: 'state', label: '状态' },
      ]"
      ><template #cell-built="{ row }">{{ date(row.built) }}</template
      ><template #cell-digest="{ row }"
        ><code :title="row.digest">{{ short(row.digest, 32) }}</code></template
      ><template #cell-cve_count="{ row }">{{ num(row.cve_count) }}</template
      ><template #cell-state="{ row }"><Status :value="row.state" /></template
    ></Table>
  </section>
  <Modal
    v-if="detail"
    :title="detail.vulnerability_id + ' · ' + detail.source"
    wide
    @close="detail = null"
    ><p class="help">
      各变体保留原始状态、评分及来源标识，以下说明为截断摘要。原始完整信息保存在对应数据库快照中。
    </p>
    <article v-for="v in detail.variants" :key="v.upstreamId" class="variant">
      <div class="section-title">
        <strong>变体 #{{ v.upstreamId }}</strong
        ><span class="severity" :class="v.severity?.toLowerCase()">{{
          v.severity
        }}</span>
      </div>
      <p>{{ v.description || "来源未提供说明" }}</p>
      <dl class="compact-dl">
        <dt>上游状态</dt>
        <dd>{{ v.status }}</dd>
        <dt>原始编号</dt>
        <dd>{{ v.reportedId }}</dd>
        <dt>最后修改</dt>
        <dd>{{ v.modifiedAt || "未提供" }}</dd>
        <dt>引用地址</dt>
        <dd class="wrap">{{ v.url || "未提供" }}</dd>
      </dl>
      <p v-if="v.descriptionTruncated" class="help">
        说明已截断；原文保存在不可变数据库快照中。
      </p>
      <details>
        <summary>查看原始评分与别名</summary>
        <pre class="code-view">{{
          JSON.stringify(
            {
              severities: v.severities,
              aliases: v.aliases,
              unscoredAssessments: v.unscoredAssessments,
            },
            null,
            2,
          )
        }}</pre>
      </details>
    </article></Modal
  >
</template>
