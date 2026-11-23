import { AbstractBaseMiddleware } from "./middleware"

export class Fetcher {
  constructor(
    private readonly middlewares: AbstractBaseMiddleware[]
  ) {}

  async fetch(
    request: Request
  ): Promise<Response> {
    for (const middleware of this.middlewares) {
      request = await middleware._processRequest(request)
    }

    let response = await fetch(request.clone())

    for (const middleware of [...this.middlewares].reverse()) {
      const processResponseReturn = await middleware._processResponse(response, request)
      response = processResponseReturn[0]
      request = processResponseReturn[1]
    }

    return response
  }
}
