import { inject, type Ref } from "vue";
import type { Row } from "./api";
export interface Context {
  user: Ref<Row | null>;
  summary: Ref<Row>;
  notify: (text: string, error?: boolean) => void;
  refresh: () => Promise<void>;
  navigate: (page: string) => void;
}
export const useApp = () => inject<Context>("trustledger")!;
