interface ConsoleQueryErrors {
  healthError: Error | null;
  modulesError: Error | null;
  healthFailureCount: number;
  modulesFailureCount: number;
}

export function hasConsoleConnectionError({
  healthError,
  modulesError,
  healthFailureCount,
  modulesFailureCount,
}: ConsoleQueryErrors): boolean {
  return (
    healthError !== null ||
    modulesError !== null ||
    healthFailureCount > 0 ||
    modulesFailureCount > 0
  );
}
