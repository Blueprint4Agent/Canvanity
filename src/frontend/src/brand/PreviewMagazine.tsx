import { useSearchParams } from "react-router-dom";
import { useState } from "react";
import { HomePage } from "../pages/main/HomePage";
import { createPreviewSpread, filterPreviewSpread } from "./examples";

export function PreviewHome() {
    const [sample] = useState(() => createPreviewSpread());
    const [params] = useSearchParams();
    return <HomePage preview={filterPreviewSpread(sample, params)} />;
}
