// Tiny promise wrapper around IndexedDB (the browser's built-in database).
// Two stores:
//   queue: transactions saved while offline, keyed by client_uuid
//   meta:  the user's category list, so the offline form can show it
// Only what is needed offline is kept on the device.

const DB_NAME = "kifaro";
const DB_VERSION = 1;

function openDb() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {          // first run: create the stores
      const db = request.result;
      if (!db.objectStoreNames.contains("queue")) db.createObjectStore("queue", { keyPath: "client_uuid" });
      if (!db.objectStoreNames.contains("meta")) db.createObjectStore("meta");
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

// Run one request inside a transaction and resolve with its result
// once the transaction has completed (so the data is really saved).
async function run(storeName, mode, makeRequest) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(storeName, mode);
    const request = makeRequest(tx.objectStore(storeName));
    tx.oncomplete = () => resolve(request.result);
    tx.onerror = () => reject(tx.error);
  });
}

export const queueAdd = (item) => run("queue", "readwrite", (s) => s.put(item));
export const queueAll = () => run("queue", "readonly", (s) => s.getAll());
export const queueDelete = (id) => run("queue", "readwrite", (s) => s.delete(id));
export const metaSet = (key, value) => run("meta", "readwrite", (s) => s.put(value, key));
export const metaGet = (key) => run("meta", "readonly", (s) => s.get(key));
