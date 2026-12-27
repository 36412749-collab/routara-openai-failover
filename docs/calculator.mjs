// USD costs refer to the whole batch, including unsuccessful attempts.
export function score({ requests, accepted, attempts, usd }) {
  for (const n of [requests, accepted, attempts]) {
    if (!Number.isSafeInteger(n) || n < 0) throw new RangeError("Use whole counts of zero or more.");
  }
  if (!requests || accepted > requests || attempts < requests)
    throw new RangeError("Use at least one request, at most one accepted result per request and at least one attempt per request.");
  if (!Number.isFinite(usd) || usd < 0) throw new RangeError("Enter a non-negative batch cost.");
  return {
    acceptance: accepted / requests,
    attemptsPerRequest: attempts / requests,
    costPerAccepted: accepted ? usd / accepted : null,
    costPerAttempt: usd / attempts,
  };
}
