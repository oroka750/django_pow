export abstract class AbstractBaseMiddleware {
/**
 * Middleware must not consume the body of the given Request/Response.
 * Use clone() if necessary.
 */
  private readonly allowedOrigins: string[] | null

  constructor(
    allowedOrigins?: string[]
  ) {
    this.allowedOrigins = allowedOrigins
      ? allowedOrigins.map(origin => new URL(origin).origin)
      : null
  }

  protected getCookie(name: string): string | null {
    const prefix = `${name}=`;

    for (const cookie of document.cookie.split(';')) {
      const trimmedCookie = cookie.trim();

      if (trimmedCookie.startsWith(prefix)) {
        return trimmedCookie.slice(prefix.length);
      }
    }

    return null;
  }

  private isAllowedOrigin(url: string): boolean {
    if (!url) return false
    try {
      const origin = new URL(url).origin
      const allowed = this.allowedOrigins ?? [location.origin]
      return allowed.includes(origin)
    } catch {
      return false
    }
  }

  protected async processRequest(request: Request): Promise<Request> {
    return request
  }

  async _processRequest(request: Request): Promise<Request> {
    if (!this.isAllowedOrigin(request.url)) return request
    return this.processRequest(request)
  }

  protected async processResponse(response: Response, request: Request): Promise<[Response, Request]> {
    return [response, request]
  }

  async _processResponse(response: Response, request: Request): Promise<[Response, Request]> {
    if (!this.isAllowedOrigin(request.url) || !this.isAllowedOrigin(response.url)) return [response, request]
    return this.processResponse(response, request)
  }
}
