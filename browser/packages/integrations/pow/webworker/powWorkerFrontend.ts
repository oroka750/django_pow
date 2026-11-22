import { PowOptions, PowWorkerCommand, PowWorkerResponseStatus, type PowWorkerRequest, type PowWorkerResponse } from '../helpers/structs';

export class PowWorkerFrontendAPI {
  /**
   * @param worker: PowWorker instance to connect via this API.
   * @param activeConnections: Dict of promises waiting for worker's response,
   * where the key is connection id (worker request/response id) and value is obj comprised of resolver and rejector.
   */
  constructor (
    private readonly worker: Worker = new Worker(new URL('./powWorker.ts', import.meta.url), { type: 'module' }),
    private readonly activeConnections = new Map<string, { resolve: (val: any) => void; reject: (err: any) => void }>()
  ) {
    this.worker.onmessage = (event: MessageEvent<PowWorkerResponse>) => {
      const { id, status, data } = event.data;
      const connection = this.activeConnections.get(id);

      if (!connection) return;

      this.activeConnections.delete(id);

      if (status === PowWorkerResponseStatus.SUCCESS) {
        connection.resolve(data);
      } else {
        connection.reject(new Error(data as string));
      }
    };

    this.worker.onerror = (event: ErrorEvent) => {
      this.rejectAll(
        new Error(event.message || 'Worker execution failed.'),
      );
    };

    this.worker.onmessageerror = () => {
      this.rejectAll(
        new Error('Failed to deserialize a Worker message.'),
      );
    };
  }


  private rejectAll(error: Error): void {
    for (const connection of this.activeConnections.values()) {
      connection.reject(error);
    }

    this.activeConnections.clear();
  }


  async solvePow(options: PowOptions): Promise<Uint8Array> {
    const id = 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
      const r = (Math.random() * 16) | 0;
      const v = c === 'x' ? r : (r & 0x3) | 0x8;
      return v.toString(16);
    });

    const request: PowWorkerRequest = {
      id,
      command: PowWorkerCommand.SOLVE_POW,
      data: options.toJSON(),
    };

    const promise = new Promise<Uint8Array>((resolve, reject) => {
      this.activeConnections.set(
        id,
        {
          resolve: async (value) => {
            if (!(value instanceof Uint8Array)) {
              reject(new Error('Invalid Worker response data.'));
              return;
            }
            await options.ensureReady();
            resolve(value);
          },
          reject
        }
      );

      try {
        this.worker.postMessage(request);
      } catch (error) {
        this.activeConnections.delete(id)
        reject(error)
      }
    });

    return promise
  }
}
