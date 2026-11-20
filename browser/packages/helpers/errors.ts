export class InvalidArgumentError extends Error {
  constructor(message?: string) {
    super(message || "Invalid argument provided.");
    this.name = "InvalidArgumentError";

    // This line is needed for older JS environments to keep the stack trace clean
    if (Error.captureStackTrace) {
      Error.captureStackTrace(this, InvalidArgumentError);
    }
  }
}

export class ExpiryError extends Error {
  constructor(message?: string) {
    super(message || "Expired argument provided.");
    this.name = "ExpiryError";

    // This line is needed for older JS environments to keep the stack trace clean
    if (Error.captureStackTrace) {
      Error.captureStackTrace(this, ExpiryError);
    }
  }
}
