import { AbstractBaseMiddleware } from "./middleware"

export class Fetcher {
  private readonly allowedOrigins: string[]

  constructor(
    private readonly middlewares: AbstractBaseMiddleware[],
    allowedOrigins?: string[]
  ) {
    this.allowedOrigins = (allowedOrigins ?? [location.origin]).map(origin => new URL(origin).origin)
  }

  // ------------------------------------------
  // Private Methods
  // ------------------------------------------

  private validateOrigin(url: string): boolean {
    if (!url) return false
    try {
      const origin = new URL(url).origin
      return this.allowedOrigins.includes(origin)
    } catch {
      return false
    }
  }

  // ------------------------------------------
  // Public Methods
  // ------------------------------------------

  async fetch(
    request: Request
  ): Promise<Response> {
    if (this.validateOrigin(request.url)) {
      for (const middleware of this.middlewares) {
        request = await middleware._processRequest(request)
      }
    }
    if (!this.validateOrigin(request.url)) throw new TypeError('Request origin is changed by middleware.')

    let response = await fetch(
      request.clone(),
      {}
    )

    if (this.validateOrigin(request.url) && this.validateOrigin(response.url)) {
      for (const middleware of [...this.middlewares].reverse()) {
        const processResponseReturn = await middleware._processResponse(response, request)
        response = processResponseReturn[0]
        request = processResponseReturn[1]
      }
    }

    return response
  }
}
