"use client";

import { useCallback, useEffect, useState } from "react";
import { callApi, type ApiError, type Job } from "@/lib/api";
import { tellMenu } from "@/lib/steps";

const CHECK_EVERY = 1500;

/**
 * Follows a store's latest job together with what the job makes, which is read from `address`.
 * Checks again until the work stops.
 */
export function useStoreWork<T>(path: string, address: string, firstJob: Job | undefined, firstContent: T) {
  const [job, setJob] = useState(firstJob);
  const [content, setContent] = useState(firstContent);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    const [jobs, latest] = await Promise.all([
      callApi<Job[]>("GET", `${path}/jobs`),
      callApi<T>("GET", `${path}${address}`),
    ]);
    if (!jobs.ok) return setError(jobs.error);
    if (!latest.ok) return setError(latest.error);
    setError(null);
    setContent(latest.data);
    setJob(jobs.data[0]);
  }, [path, address]);

  const working = job?.status === "queued" || job?.status === "running" ? job : null;
  const isWorking = working !== null;
  useEffect(() => {
    if (!isWorking) return;
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    // One check at a time, so that a slow connection never builds up a queue.
    const check = async () => {
      await refresh();
      if (!stopped) timer = setTimeout(check, CHECK_EVERY);
    };
    timer = setTimeout(check, CHECK_EVERY);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [isWorking, refresh]);

  // The work may have finished a step, or may wait for the owner now.
  useEffect(() => tellMenu(), [job?.id, job?.status, job?.waiting_for]);

  /** Sends one action, then shows the new state. Returns the problem, if any. AI work needs its price. */
  async function act(method: string, target: string, body?: unknown, price?: number): Promise<ApiError | null> {
    setBusy(true);
    setError(null);
    const result = await callApi(method, `${path}${target}`, body, price);
    // A store that waits for a place has done what was asked. The page then says so.
    if (result.ok || result.error.code === "waiting_for_server") await refresh();
    // What would be lost is a question, which the page asks where the button was.
    else if (!result.error.fields && !result.error.losses) setError(result.error);
    setBusy(false);
    return result.ok ? null : result.error;
  }

  return { job, content, error, busy, working, act, refresh };
}
