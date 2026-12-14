// macOS privacy permissions, re-checked whenever the window gets focus (the user may have just changed them).
import { useCallback, useEffect, useState } from "react";
import { permissionsStatus, type Permissions } from "../services/native";

export function usePermissions() {
  const [perms, setPerms] = useState<Permissions | null>(null);
  const refresh = useCallback(() => permissionsStatus().then(setPerms).catch(() => {}), []);
  useEffect(() => {
    refresh();
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, [refresh]);
  const missing = !!perms?.needed && (!perms.screen || !perms.input);
  return { perms, missing, refresh };
}
