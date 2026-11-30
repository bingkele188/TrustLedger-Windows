<script setup lang="ts">
import { ref, onMounted, computed } from "vue";
import {
  Plus,
  Search,
  Upload,
  Package,
  Download,
  RefreshCw,
} from "lucide-vue-next";
import { api, type Row, date, short } from "../api";
import { useApp } from "../context";
import Heading from "../components/Heading.vue";
import Table from "../components/Table.vue";
import Modal from "../components/Modal.vue";
import Status from "../components/Status.vue";
const { user, notify, refresh, navigate } = useApp();
const rows = ref<Row[]>([]),
  query = ref(""),
  loading = ref(false),
  creating = ref(false),
  details = ref<Row | null>(null),
  uploading = ref<Row | null>(null),
  busy = ref(false),
  error = ref(""),
  file = ref<File | null>(null),
  form = ref({ name: "", slug: "", ecosystem: "Java", description: "" }),
  version = ref("1.0.0"),
  kind = ref("ZIP");
const ecosystem = ref("all");
const visibleRows = computed(() =>
  rows.value.filter(
    (r) => ecosystem.value === "all" || r.ecosystem === ecosystem.value,
  ),
);
async function load() {
  loading.value = true;
  try {
    rows.value = (
      await api("/software?q=" + encodeURIComponent(query.value))
    ).items;
  } catch (e) {
    notify((e as Error).message, true);
  } finally {
    loading.value = false;
  }
}
async function create() {
  busy.value = true;
  error.value = "";
  try {
    await api("/software", "POST", form.value);
    creating.value = false;
    form.value = { name: "", slug: "", ecosystem: "Java", description: "" };
    notify("软件已登记，身份正在等待链上确认");
    await load();
    await refresh();
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
async function open(row: Row) {
  try {
    details.value = await api("/software/" + row.id);
  } catch (e) {
    notify((e as Error).message, true);
  }
}
function upload(row: Row) {
  uploading.value = row;
  file.value = null;
  error.value = "";
  version.value = "1.0.0";
}
async function send() {
  if (!file.value) {
    error.value = "请先选择文件";
    return;
  }
  busy.value = true;
  error.value = "";
  try {
    const data = new FormData();
    data.append("version", version.value);
    data.append("kind", kind.value);
    data.append("file", file.value);
    await api("/software/" + uploading.value!.id + "/versions", "POST", data);
    uploading.value = null;
    details.value = null;
    notify("上传成功，已创建真实分析任务");
    navigate("analyses");
    refresh();
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
async function rescan(row: Row) {
  try {
    await api("/versions/" + row.id + "/analyze", "POST");
    notify("已创建新的分析记录，旧报告保留");
    details.value = null;
    navigate("analyses");
  } catch (e) {
    notify((e as Error).message, true);
  }
}
onMounted(load);
</script>
<template>
  <Heading
    eyebrow="SOFTWARE INVENTORY"
    title="软件资产"
    description="为每个软件建立身份，按版本管理分析与发布。"
    ><button
      v-if="['ADMIN', 'PUBLISHER'].includes(user?.role)"
      class="primary"
      @click="
        creating = true;
        error = '';
      "
    >
      <Plus :size="18" />登记软件
    </button></Heading
  >
  <section class="panel">
    <div class="collection-header">
      <div>
        <span class="tone-icon blue"><Package :size="20" /></span>
        <h2>软件目录</h2>
        <span class="soft-tag">{{ rows.length }} 个项目</span>
      </div>
      <span class="muted">一个软件，一份持续积累的可信档案</span>
    </div>
    <div class="toolbar">
      <form class="search" @submit.prevent="load">
        <Search :size="18" /><input
          v-model="query"
          aria-label="搜索软件"
          placeholder="搜索名称或英文标识"
        /><button type="submit">搜索</button>
      </form>
      <span class="muted">{{ rows.length }} 个项目</span
      ><button class="icon-button" aria-label="刷新软件列表" @click="load">
        <RefreshCw :size="18" :class="{ spin: loading }" />
      </button>
    </div>
    <div class="filter-tabs" aria-label="按技术生态筛选">
      <button
        v-for="item in ['all', 'Java', 'Node.js']"
        :key="item"
        :class="{ selected: ecosystem === item }"
        :aria-pressed="ecosystem === item"
        @click="ecosystem = item"
      >
        {{ item === "all" ? "全部软件" : item
        }}<span>{{
          item === "all"
            ? rows.length
            : rows.filter((r) => r.ecosystem === item).length
        }}</span>
      </button>
    </div>
    <Table
      :rows="visibleRows"
      :columns="[
        { key: 'name', label: '软件名称' },
        { key: 'ecosystem', label: '技术生态' },
        { key: 'state', label: '数字身份' },
        { key: 'version_count', label: '版本数' },
        { key: 'created', label: '登记时间' },
      ]"
      empty="登记你的第一个软件"
      ><template #cell-name="{ row }"
        ><button class="name-link" @click="open(row)">
          <span class="software-icon"><Package :size="20" /></span
          ><span
            ><strong>{{ row.name }}</strong
            ><small>{{ row.slug }}</small></span
          >
        </button></template
      ><template #cell-ecosystem="{ row }"
        ><span class="soft-tag">{{ row.ecosystem }}</span></template
      ><template #cell-state="{ row }"
        ><Status
          :value="row.pending_operation ? 'PENDING' : row.state" /></template
      ><template #cell-created="{ row }">{{ date(row.created) }}</template
      ><template #actions="{ row }"
        ><button class="text-button" @click="open(row)">查看</button
        ><button
          v-if="
            row.owner === user?.id &&
            row.state === 'ACTIVE' &&
            !row.pending_operation
          "
          class="secondary small"
          @click="upload(row)"
        >
          <Upload :size="15" />上传版本
        </button></template
      ></Table
    >
  </section>
  <div class="info-strip">
    <Package :size="20" />
    <p>
      支持 Java 与 Node.js。上传包含 JAR 或依赖锁文件的 ZIP，也可以直接上传 SPDX
      2.3 / CycloneDX 1.6–1.7 格式的 SBOM。
    </p>
    <a href="/assets/node-sample.zip" download class="text-button"
      ><Download :size="16" />下载 Node.js 样例</a
    >
  </div>
  <Modal v-if="creating" title="登记软件" @close="creating = false"
    ><form class="form-grid" @submit.prevent="create">
      <label
        >软件名称<input
          v-model="form.name"
          required
          maxlength="100"
          placeholder="例如：校园服务平台" /></label
      ><label
        >英文标识<input
          v-model="form.slug"
          required
          pattern="[a-z][a-z0-9-]{2,47}"
          placeholder="campus-service"
        /><small>3—48位小写字母、数字及连字符，同一组织内唯一。</small></label
      ><label
        >技术生态<select v-model="form.ecosystem">
          <option>Java</option>
          <option>Node.js</option>
        </select></label
      ><label
        >项目说明<textarea
          v-model="form.description"
          maxlength="500"
          rows="3"
          placeholder="描述软件用途与维护范围"
        ></textarea>
      </label>
      <p class="help">系统会创建软件 DID，并将身份文档摘要登记到联盟链。</p>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <div class="form-actions">
        <button type="button" class="secondary" @click="creating = false">
          取消</button
        ><button class="primary" :disabled="busy">
          {{ busy ? "正在登记…" : "登记并创建身份" }}
        </button>
      </div>
    </form></Modal
  >
  <Modal
    v-if="uploading"
    :title="'上传版本 · ' + uploading.name"
    @close="uploading = null"
    ><form class="form-grid" @submit.prevent="send">
      <label
        >版本号<input
          v-model="version"
          required
          maxlength="64"
          placeholder="1.0.0" /></label
      ><label
        >文件类型<select v-model="kind">
          <option value="ZIP">软件压缩包 ZIP</option>
          <option value="SBOM">已有 SBOM（JSON）</option>
        </select></label
      ><label class="file-zone"
        ><Upload :size="28" /><strong>{{
          file?.name || "选择要分析的文件"
        }}</strong
        ><span>{{
          kind === "ZIP"
            ? "ZIP ≤ 32MB，包含依赖锁文件或 JAR"
            : "SPDX 2.x / CycloneDX JSON ≤ 32MB"
        }}</span
        ><input
          type="file"
          :accept="kind === 'ZIP' ? '.zip' : '.json'"
          required
          @change="
            file = ($event.target as HTMLInputElement).files?.[0] || null
          "
      /></label>
      <p class="help">不会执行压缩包中的程序。扫描固定使用当前漏洞库快照。</p>
      <p v-if="error" class="error">{{ error }}</p>
      <div class="form-actions">
        <button class="secondary" type="button" @click="uploading = null">
          取消</button
        ><button class="primary" :disabled="busy">
          {{ busy ? "正在上传…" : "上传并分析" }}
        </button>
      </div>
    </form></Modal
  >
  <Modal v-if="details" :title="details.name" wide @close="details = null"
    ><div class="detail-top">
      <span class="software-icon large"><Package :size="30" /></span>
      <div>
        <h3>{{ details.slug }}</h3>
        <p>{{ details.description || "尚未添加项目说明" }}</p>
      </div>
      <Status :value="details.state" />
    </div>
    <dl class="detail-dl">
      <dt>数字身份</dt>
      <dd class="mono wrap">{{ details.did }}</dd>
      <dt>技术生态</dt>
      <dd>{{ details.ecosystem }}</dd>
      <dt>身份修订</dt>
      <dd>
        第 {{ details.revision }} 版 · 密钥第 {{ details.key_revision }} 版
      </dd>
    </dl>
    <div class="section-title">
      <h3>软件版本</h3>
      <button
        v-if="details.owner === user?.id && details.state === 'ACTIVE'"
        class="primary small"
        @click="upload(details)"
      >
        <Plus :size="16" />上传版本
      </button>
    </div>
    <Table
      :rows="details.versions"
      :columns="[
        { key: 'label', label: '版本' },
        { key: 'filename', label: '原始文件' },
        { key: 'artifact_hash', label: 'SHA-256' },
        { key: 'analysis_count', label: '分析次数' },
      ]"
      empty="还没有上传版本"
      ><template #cell-artifact_hash="{ row }"
        ><span class="mono" :title="row.artifact_hash">{{
          short(row.artifact_hash)
        }}</span></template
      ><template #actions="{ row }"
        ><button
          v-if="details.owner === user?.id && details.state === 'ACTIVE'"
          class="text-button"
          @click="rescan(row)"
        >
          重新分析
        </button></template
      ></Table
    ></Modal
  >
</template>
