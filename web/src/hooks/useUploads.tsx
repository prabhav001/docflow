/* Upload state lives above the router, so progress survives page changes. */
import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from "react";
import { limiter, uploadFile, validateFile } from "../lib/upload";

export interface UploadItem {
  key: number;
  file: File;
  progress: number;
  state: "waiting" | "uploading" | "done" | "error";
  error?: string;
}

interface Uploads {
  items: UploadItem[];
  add: (files: File[]) => void;
  retry: (item: UploadItem) => void;
}

const Context = createContext<Uploads | null>(null);
const inParallel = limiter(3);

export function UploadProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<UploadItem[]>([]);
  const nextKey = useRef(0);
  const queryClient = useQueryClient();

  const update = useCallback((key: number, change: Partial<UploadItem>) => {
    setItems((all) => all.map((item) => (item.key === key ? { ...item, ...change } : item)));
  }, []);

  const start = useCallback(
    (item: UploadItem) =>
      void inParallel(async () => {
        update(item.key, { state: "uploading", error: undefined, progress: 0 });
        try {
          await uploadFile(item.file, (progress) => update(item.key, { progress }));
          update(item.key, { state: "done", progress: 1 });
        } catch (error) {
          update(item.key, { state: "error", error: (error as Error).message });
        }
        await queryClient.invalidateQueries({ queryKey: ["documents"] });
      }),
    [queryClient, update],
  );

  const add = useCallback(
    (files: File[]) => {
      const added: UploadItem[] = files.map((file) => {
        const error = validateFile(file);
        const base = { key: nextKey.current++, file, progress: 0 };
        return error ? { ...base, state: "error", error } : { ...base, state: "waiting" };
      });
      setItems((all) => [...added, ...all]);
      added.filter((item) => item.state === "waiting").forEach(start);
    },
    [start],
  );

  return <Context.Provider value={{ items, add, retry: start }}>{children}</Context.Provider>;
}

// eslint-disable-next-line react/only-export-components
export function useUploads(): Uploads {
  const value = useContext(Context);
  if (!value) throw new Error("useUploads needs an UploadProvider");
  return value;
}
