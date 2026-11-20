import { Middleware } from '@/web/packages/helpers/structs'
import { PowRequest, PowRequestStatusCode, PowResponse } from './helpers/structs'
import { PowWorkerFrontendAPI } from './webworker/powWorkerFrontend'
import { ref } from 'vue';

export class PowMiddleware extends Middleware {
  constructor(
    readonly httpHeaderPowRequest: string,
    readonly httpHeaderPowResponse: string,
    readonly httpHeaderPowResponseResult: string,
    readonly lsKeyCurrentPowResponse: string = "currentPowResponse",
    readonly lsKeyNextPowResponse: string = "nextPowResponse",
  ) {
    super()
  }

  private readonly workerAPI = new PowWorkerFrontendAPI()
  private readonly supportsWebLocks: boolean = typeof navigator !== "undefined" && typeof navigator.locks?.request === "function"
  private readonly storage: Storage = this.supportsWebLocks ? localStorage : sessionStorage

  // ------------------------------------------
  // Adaptor Properties / Methods
  // ------------------------------------------

  protected rotations: number = 0
  protected rotationsLocal: Promise<void> = Promise.resolve()
  protected signalStatusUpdate(): void {}

  // ------------------------------------------
  // Private Methods
  // ------------------------------------------

  private async rotatePowResponse(
    powRequest: PowRequest,
    sentPowResponse: string | null = null
  ): Promise<void> {
    const rotatePowResponse = async () => {
      const getPowResponse = async (key: string): Promise<PowResponse | null> => {
        const rawPowResponse = this.storage.getItem(key)
        if (!rawPowResponse) return null

        try {
          const powResponse = PowResponse.fromJSON(rawPowResponse)
          await powResponse.options.ensureReady()
          return powResponse

        } catch (error) {
          console.log(`Discarding invalid ${key}:`, error)
          this.storage.removeItem(key)
          return null
        }
      }

      // Get storage entries.
      let nextPowResponse: PowResponse | null = await getPowResponse(this.lsKeyNextPowResponse)
      let currentPowResponse: PowResponse | null = await getPowResponse(this.lsKeyCurrentPowResponse)

      // Prevent wasting valid powResponse generated in same/other tabs concurrently.
      if (
        (currentPowResponse && currentPowResponse.toJSON() !== sentPowResponse)
        || (nextPowResponse && powRequest.status !== PowRequestStatusCode.REQUIRED)
      ) {
        return
      }

      // Start rotation.
      if (!nextPowResponse) {
        const nonce = await this.workerAPI.solvePow(powRequest.options)
        nextPowResponse = new PowResponse(powRequest.options, nonce)
      }

      if (!currentPowResponse || powRequest.status === PowRequestStatusCode.REQUIRED) {
        this.storage.setItem(this.lsKeyCurrentPowResponse, nextPowResponse.toJSON())
        this.storage.removeItem(this.lsKeyNextPowResponse)
        return
      } else {
        this.storage.setItem(this.lsKeyNextPowResponse, nextPowResponse.toJSON())
        return
      }
    }

    try {
      this.rotations++
      this.signalStatusUpdate()

      if (this.supportsWebLocks) {
        await navigator.locks.request("pow:rotate", rotatePowResponse)

      } else {
        const rotation = this.rotationsLocal.then(rotatePowResponse)

        this.rotationsLocal = rotation.then(
          () => undefined,
          () => undefined,
        )

        await rotation

      }
    } finally {
      this.rotations--
      this.signalStatusUpdate()
    }
  }

  // ------------------------------------------
  // Public Methods
  // ------------------------------------------

  override async processRequest(request: Request): Promise<Request> {
    const powResponse = this.storage.getItem(this.lsKeyCurrentPowResponse)
    if (powResponse) {
      request.headers.set(this.httpHeaderPowResponse, powResponse)
    } else {
      request.headers.delete(this.httpHeaderPowResponse)
    }

    return request
  }

  override async processResponse(
    response: Response,
    request: Request,
  ): Promise<[Response, Request]> {
    if (!(response.headers.has(this.httpHeaderPowRequest))) {
      return [response, request]
    }

    const powRequest = PowRequest.fromJSON(response.headers.get(this.httpHeaderPowRequest))
    const sentPowResponse = request.headers.get(this.httpHeaderPowResponse)
    const rotation = this.rotatePowResponse(powRequest, sentPowResponse).catch(console.error)

    // Handle pow request with REQUIRED
    if (response.status === 403 && powRequest.status === PowRequestStatusCode.REQUIRED) {
      await rotation

      // Refetch
      const retryRequest = await this.processRequest(request)
      const retryResponse = await fetch(retryRequest.clone())

      if (retryResponse.headers.has(this.httpHeaderPowRequest)) {
        const retryPowRequest = PowRequest.fromJSON(
          retryResponse.headers.get(this.httpHeaderPowRequest),
        )
        this.rotatePowResponse(retryPowRequest)

        if (retryPowRequest.status === PowRequestStatusCode.REQUIRED) {
          throw new Error('PoW response was rejected after retry.')
        }
      }

      request = retryRequest
      response = retryResponse
    }

    return [response, request]
  }
}


export class VuePowMiddleware extends PowMiddleware {
  // Define Vue reactive properties
  readonly isRotating = ref(false)

  protected override signalStatusUpdate(): void {
    if (this.rotations > 0) {
      this.isRotating.value = true
    } else {
      this.isRotating.value = false
    }
  }
}

export const powMiddleware = new VuePowMiddleware(
  'X-POWRequest',
  'X-POWResponse',
  'X-POWResponse-Result',
);
