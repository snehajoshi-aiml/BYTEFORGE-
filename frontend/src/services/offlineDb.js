const DB_NAME = 'byteforge_offline_db'
const DB_VERSION = 1

export const STORES = {
  SNAPSHOTS: 'snapshots',
  HAZARD_QUEUE: 'hazard_queue',
}

let dbPromise = null

function getIndexedDbApi() {
  if (typeof globalThis === 'undefined' || !globalThis.indexedDB) {
    return null
  }
  return globalThis.indexedDB
}

export function openOfflineDb() {
  const idb = getIndexedDbApi()
  if (!idb) {
    return Promise.reject(new Error('IndexedDB is not available in this browser environment.'))
  }
  if (dbPromise) {
    return dbPromise
  }

  dbPromise = new Promise((resolve, reject) => {
    const request = idb.open(DB_NAME, DB_VERSION)

    request.onupgradeneeded = () => {
      const db = request.result
      if (!db.objectStoreNames.contains(STORES.SNAPSHOTS)) {
        db.createObjectStore(STORES.SNAPSHOTS, { keyPath: 'key' })
      }
      if (!db.objectStoreNames.contains(STORES.HAZARD_QUEUE)) {
        const queueStore = db.createObjectStore(STORES.HAZARD_QUEUE, { keyPath: 'localId' })
        queueStore.createIndex('status', 'status', { unique: false })
        queueStore.createIndex('client_request_id', 'client_request_id', { unique: true })
      }
    }

    request.onsuccess = () => {
      const db = request.result
      db.onversionchange = () => {
        db.close()
        dbPromise = null
      }
      resolve(db)
    }

    request.onerror = () => {
      dbPromise = null
      reject(request.error || new Error('Failed to open IndexedDB'))
    }
  })

  return dbPromise
}

export async function closeAndResetOfflineDbForTests() {
  if (dbPromise) {
    try {
      const db = await dbPromise
      db.close()
    } catch {
      // ignore close errors during test teardown
    }
    dbPromise = null
  }
}

function runTransaction(storeName, mode, operation) {
  return openOfflineDb().then(
    (db) =>
      new Promise((resolve, reject) => {
        const tx = db.transaction(storeName, mode)
        const store = tx.objectStore(storeName)
        let result
        try {
          result = operation(store)
        } catch (err) {
          reject(err)
          return
        }

        tx.oncomplete = () => {
          if (result && typeof result === 'object' && 'result' in result) {
            resolve(result.result)
          } else {
            resolve(result)
          }
        }
        tx.onerror = () => reject(tx.error || new Error(`IndexedDB transaction failed on ${storeName}`))
        tx.onabort = () => reject(tx.error || new Error(`IndexedDB transaction aborted on ${storeName}`))
      })
  )
}

export function getSnapshotRecord(key) {
  return runTransaction(STORES.SNAPSHOTS, 'readonly', (store) => store.get(key))
}

export function putSnapshotRecord(record) {
  return runTransaction(STORES.SNAPSHOTS, 'readwrite', (store) => store.put(record))
}

export function getAllSnapshotRecords() {
  return runTransaction(STORES.SNAPSHOTS, 'readonly', (store) => store.getAll())
}

export function getAllQueueRecords() {
  return runTransaction(STORES.HAZARD_QUEUE, 'readonly', (store) => store.getAll())
}

export function getQueueRecord(localId) {
  return runTransaction(STORES.HAZARD_QUEUE, 'readonly', (store) => store.get(localId))
}

export function putQueueRecord(record) {
  return runTransaction(STORES.HAZARD_QUEUE, 'readwrite', (store) => store.put(record))
}

export function deleteQueueRecord(localId) {
  return runTransaction(STORES.HAZARD_QUEUE, 'readwrite', (store) => store.delete(localId))
}
