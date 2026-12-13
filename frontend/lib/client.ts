export class RequestError extends Error {
  constructor(public readonly status: number, message: string, public readonly code?: string) { super(message); }
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  try {
    const response = await fetch(`/api/olivesmart/${path}`, { cache: 'no-store', ...options });
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new RequestError(response.status, error.message ?? 'Une erreur est survenue.', error.code);
    }
    if (response.status === 204) return undefined as T;
    return await response.json() as T;
  } catch (error) {
    if (options.signal?.aborted || error instanceof RequestError) throw error;
    throw new RequestError(503, 'Impossible de joindre le service. Vérifiez votre connexion puis réessayez.');
  }
}

export function post<T>(path: string, data: object) {
  return request<T>(path, {
    method: 'POST',
    body: JSON.stringify(data),
    headers: { 'Content-Type': 'application/json' },
  });
}
