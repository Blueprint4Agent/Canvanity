import { publicPath } from "../../../utils/basePath";

export const illustrations: Record<string, string> = {
    sketch: "plaza/seochon",
    weekend: "plaza/coast",
    type: "type",
    focus: "explore/play",
    frame: "explore/learn",
    reading: "plaza/reading",
};

export function Artwork({ art }: { art: string }) {
    return (
        <span className="plaza-art" aria-hidden="true">
            {art === "type" ? (
                <span>글</span>
            ) : (
                <img src={publicPath(`images/${art}.webp`)} alt="" />
            )}
        </span>
    );
}
