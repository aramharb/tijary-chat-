/// Outcome of an operation that can fail, passed across layers instead of
/// throwing into widgets.
sealed class Result<T> {
  const Result();
}

final class Ok<T> extends Result<T> {
  const Ok(this.value);
  final T value;
}

final class Err<T> extends Result<T> {
  const Err(this.failure);
  final AppFailure failure;
}

/// Typed failures. Switches over them stay exhaustive.
sealed class AppFailure {
  const AppFailure();
}

/// No network, or the server could not be reached.
final class OfflineFailure extends AppFailure {
  const OfflineFailure();
}

/// The server answered with an error, or the answer could not be read.
final class ServerFailure extends AppFailure {
  const ServerFailure([this.detail = '']);
  final String detail;
}

/// Too many questions in a short time (HTTP 429).
final class RateLimitedFailure extends AppFailure {
  const RateLimitedFailure();
}

/// The question is longer than the server accepts.
final class TooLongFailure extends AppFailure {
  const TooLongFailure(this.max);
  final int max;
}
