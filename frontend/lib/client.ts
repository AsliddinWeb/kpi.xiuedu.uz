export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

type Options = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  json?: unknown;
  form?: FormData;
  /** Fayl yuborilayotganda 0..1 oralig'ida yuborilgan qism */
  onProgress?: (fraction: number) => void;
};

let refreshing: Promise<boolean> | null = null;
let lastRefresh = 0;

/** Access token 15 daqiqa yashaydi. Bir vaqtda faqat bitta yangilash so'rovi ketadi. */
export function refreshSession(): Promise<boolean> {
  refreshing ??= fetch("/api/v1/auth/refresh", { method: "POST" })
    .then((res) => {
      if (res.ok) lastRefresh = Date.now();
      return res.ok;
    })
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

export function sinceRefresh(): number {
  return Date.now() - lastRefresh;
}

/** fetch yuklash jarayonini ko'rsatmaydi, shuning uchun fayllar XMLHttpRequest bilan yuboriladi. */
function sendWithProgress(path: string, method: string, form: FormData, onProgress: (fraction: number) => void): Promise<Response> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open(method, `/api/v1${path}`);
    xhr.setRequestHeader("Accept-Language", document.documentElement.lang);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0) onProgress(event.loaded / event.total);
    };
    xhr.onload = () => resolve(new Response(xhr.status === 204 ? null : xhr.responseText, { status: xhr.status }));
    xhr.onerror = () => reject(new TypeError("network"));
    xhr.onabort = () => reject(new TypeError("aborted"));
    xhr.send(form);
  });
}

function send(path: string, { method = "GET", json, form, onProgress }: Options) {
  if (form && onProgress) return sendWithProgress(path, method, form, onProgress);
  return fetch(`/api/v1${path}`, {
    method,
    headers: {
      "Accept-Language": document.documentElement.lang,
      ...(json !== undefined ? { "Content-Type": "application/json" } : {}),
    },
    body: form ?? (json !== undefined ? JSON.stringify(json) : undefined),
  });
}

export async function api<T = void>(path: string, options: Options = {}): Promise<T> {
  let res: Response;
  try {
    res = await send(path, options);
    if (res.status === 401 && !path.startsWith("/auth/login")) {
      if (!(await refreshSession())) {
        window.location.assign(`/login?next=${encodeURIComponent(window.location.pathname + window.location.search)}`);
        throw new ApiError("", 401);
      }
      res = await send(path, options);
    }
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError("", 0);
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(typeof body?.detail === "string" ? body.detail : "", res.status);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

/** Faqat shu saytning o'z sahifasiga qaytaradi (ochiq yo'naltirishning oldi olinadi). */
export function safeNext(next: string | null | undefined): string {
  if (!next || !/^\/(?![/\\])/.test(next)) return "/dashboard";
  // Brauzer tab va yangi qatorni tashlab yuboradi: "/\t/boshqa.uz" ham tashqi manzilga aylanib qolardi.
  for (const char of next) if (char.charCodeAt(0) < 32 || char === "\\") return "/dashboard";
  const url = new URL(next, window.location.origin);
  return url.origin === window.location.origin ? url.pathname + url.search + url.hash : "/dashboard";
}
