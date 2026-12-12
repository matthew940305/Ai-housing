export function createApi(base = '') {
  async function request(path, method = 'GET', body) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);
    try {
      const response = await fetch(base + path, {
        method, signal: controller.signal,
        ...(body === undefined ? {} : {
          headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)
        })
      });
      const data = await response.json();
      if (!response.ok) {
        const error = new Error(data.error?.message || `讀取失敗（HTTP ${response.status}）`);
        error.details = data.error?.details || [];
        error.code = data.error?.code;
        throw error;
      }
      return data;
    } catch (error) {
      if (error.name === 'AbortError') throw new Error('連線逾時，請確認後端仍在執行後重試。');
      if (error instanceof TypeError) throw new Error('無法連線，請確認後端仍在執行。畫面不會用模擬資料取代資料庫。');
      throw error;
    } finally {
      clearTimeout(timeout);
    }
  }
  return {
    health: () => request('/health'),
    list: (filters = {}) => {
      const query = new URLSearchParams();
      for (const [key, value] of Object.entries(filters)) {
        for (const item of Array.isArray(value) ? value : [value]) {
          if (item !== '' && item !== undefined && item !== null) query.append(key, String(item));
        }
      }
      return request('/properties?' + query.toString());
    },
    preview: payload => request('/imports/preview', 'POST', payload),
    update: (id, patch) => request('/properties/' + encodeURIComponent(id), 'PATCH', patch),
    commit: (payload, requestId) => request('/imports/commit', 'POST', {...payload, request_id: requestId})
  };
}
