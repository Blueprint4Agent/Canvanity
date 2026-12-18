import { createContext, useContext } from "react";
import * as boards from "../../api/boards/boardsApi";
import * as feed from "../../api/canvasFeed/canvasFeedApi";
import * as interests from "../../api/interests/interestsApi";

export type CommunityApi = {
    boards: Omit<typeof boards, "BoardRequestError">;
    feed: typeof feed;
    interests: typeof interests;
};

const Context = createContext<CommunityApi>({ boards, feed, interests });
export const CommunityApiProvider = Context.Provider;
export const useCommunityApi = () => useContext(Context);
