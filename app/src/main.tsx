import ReactDOM from "react-dom/client";
import App from "./app/App";

// No StrictMode: its double effects would double-register the engine listener in dev.
ReactDOM.createRoot(document.getElementById("root") as HTMLElement).render(<App />);
