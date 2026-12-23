import { plazaSpread, type PlazaSpread } from "../utils/plazaSpread";
import { interestCatalog } from "./previewInterests";
import type { User } from "../api/auth/authApi";
import type { BoardCreateInput, BoardHome, BoardSummary } from "../api/boards/boardsApi";
import type { FeedItem } from "../api/canvasFeed/canvasFeedApi";

export const author: User = {
    id: 1,
    role: "user",
    name: "서윤",
    handle: "yoon.draws",
    bio: "서울의 오래된 건물과 골목을 그립니다. 주말에는 작은 드로잉 모임을 열어요.",
    location: "KR:11",
    interests: ["art", "travel", "design"],
    email: "yoon@example.com",
    created_at: "2025-03-14T07:00:00Z",
    has_password: false,
    is_verified: true,
};

export const interests = interestCatalog.items;

const descriptions = [
    ["sketch", "골목 화첩", "산책하다 멈춰 선 풍경을 한 장씩 그려요.", "art"],
    ["weekend", "기차로 하루 여행", "역에서 시작하는 당일치기 코스를 나눠요.", "travel"],
    ["type", "글자 수집실", "거리의 간판부터 책 표지까지, 눈에 남은 타이포그래피.", "design"],
    ["reading", "밤의 독서 모임", "잠들기 전 읽은 책을 함께 이야기하는 곳.", "reading"],
];

const subscribedTopics = [0, 3, 2];
export const previewSubscriptions = subscribedTopics.map((index) => {
    const [slug, name] = descriptions[index];
    return { slug, name };
});

export const defaultBoard = descriptions[0][0];
export const defaultShelf = "journal";
const shelfInfo = [
    [defaultShelf, "작업 노트", "오늘의 발견과 작업 과정을 공유해요."],
    ["tips", "추천과 질문", "처음 시작하는 사람을 위한 팁을 모아요."],
    ["notice", "모임 소식", "다음에 함께할 일정을 확인하세요."],
];

export function id(number: number) {
    return "b4a00000-0000-4000-8000-" + String(number).padStart(12, "0");
}

export function makeBoard(input: BoardCreateInput, index: number, owner = author.id): BoardHome {
    const board: BoardSummary = {
        ...input,
        interest_ids: input.interest_ids ?? [],
        id: id(index),
        owner_id: owner,
        revision: 1,
        created_at: "2025-09-21T10:00:00Z",
        status: "active",
    };
    const grade = { id: id(200 + index), name: "멤버", rank: 0, is_default: true };
    return {
        board,
        grades: [grade],
        rules: "직접 만든 작업을 공유하고, 다른 사람의 작품을 인용할 때는 출처를 남겨 주세요.",
        membership: {
            status: "active",
            role: owner === author.id ? "owner" : "member",
            grade_id: grade.id,
            grade_name: grade.name,
        },
        layout: { schema_version: 1, widgets: [] },
        layout_revision: 1,
        widget_data: [],
        can_manage_media: owner === author.id,
        shelves: shelfInfo.map(([slug, name, description], i) => ({
            id: id(1000 + index * 10 + i),
            slug,
            name,
            description,
            classification: "manual",
            is_default: i === 0,
            purpose: i === 2 ? "notice" : "general",
            sort_order: i,
            icon: i === 2 ? "megaphone" : "messages-square",
            capabilities: {
                read_canvas: true,
                create_canvas: i !== 2,
                react: true,
                create_comment: true,
            },
        })),
    };
}

// Ordered by publication date. Board widgets and filtered views share the same posts.
const entries: [number, number, string, string, string][] = [
    [
        0,
        0,
        "비가 그친 뒤, 서촌",
        "젖은 기와 위로 번지는 빛을 남색 잉크 하나로 담아 봤어요.",
        "서울 산책 펜드로잉",
    ],
    [
        1,
        0,
        "첫차를 타고 강릉으로",
        "역에서 바다까지, 천천히 걸어도 반나절이면 충분한 코스입니다.",
        "강릉 산책",
    ],
    [
        2,
        0,
        "을지로의 한글 간판들",
        "세운상가에서 인쇄 골목까지. 오래된 글자 열두 개를 수집했습니다.",
        "서울 타이포그래피",
    ],
    [
        3,
        0,
        "한 문장을 오래 읽는 법",
        "같은 문장을 일주일 간격으로 다시 필사하며 달라진 생각들.",
        "필사 에세이",
    ],
    [
        0,
        0,
        "창가에 앉아 그린 오후",
        "유리 너머로 겹쳐 보이는 풍경을 두 가지 색으로 나눠 그렸어요.",
        "수채화 카페",
    ],
    [
        0,
        1,
        "작은 가방에 넣는 화구",
        "잉크가 새지 않는 펜과 손바닥만 한 팔레트, 그리고 접이식 물통.",
        "준비물 펜드로잉",
    ],
    [
        0,
        0,
        "성수동 붉은 벽돌집",
        "벽돌을 하나씩 그리지 않고도 질감을 살려 보았습니다.",
        "서울 펜드로잉",
    ],
    [
        1,
        1,
        "여행 노트 한 장에 담기",
        "이동 경로와 영수증을 함께 붙일 때 쓰는 작은 요령이에요.",
        "여행노트",
    ],
    [0, 0, "북촌의 겨울 아침", "사람들이 오기 전, 문을 열지 않은 가게 앞에 앉았어요.", "서울 산책"],
    [
        2,
        1,
        "제목과 본문의 간격",
        "크기가 다른 글자를 나란히 배치할 때 확인하는 세 가지.",
        "편집 디자인",
    ],
    [
        0,
        0,
        "한강 다리 아래의 그늘",
        "넓은 그림자부터 칠하고 마지막에 자전거 한 대를 그려 넣었어요.",
        "수채화 서울",
    ],
    [
        3,
        1,
        "처음 읽는 산문집 추천",
        "잠깐씩 꺼내 읽기에 좋은 짧은 산문집 세 권을 골랐습니다.",
        "에세이 추천",
    ],
    [
        0,
        2,
        "토요일, 덕수궁 돌담길에서",
        "오전 열 시에 대한문 앞에서 만나요. 처음 오시는 분도 환영해요.",
        "서울 모임",
    ],
    [
        1,
        2,
        "다음 여행지는 군산입니다",
        "항구에서 시작해 철길 마을까지 걸어볼 예정이에요.",
        "군산 모임",
    ],
    [
        0,
        0,
        "지하철에서 3분 크로키",
        "다음 역에 도착하기 전까지 보이는 자세만 빠르게 기록했어요.",
        "크로키",
    ],
    [
        3,
        2,
        "이번 달의 책을 정해요",
        "이번에는 각자 좋아하는 시집을 한 권씩 가져오기로 했어요.",
        "모임 시집",
    ],
    [
        0,
        0,
        "오래된 세탁소 앞에서",
        "파란 차양과 하얀 셔츠가 바람에 흔들리던 순간입니다.",
        "펜드로잉 산책",
    ],
    [
        2,
        2,
        "독립 서점 표지 산책",
        "서가에서 발견한 표지를 한 장씩 골라 이야기합니다.",
        "디자인 모임",
    ],
];

// Pick one story per subject so its illustration is never repeated on a spread.
export function createPreviewSpread(random = Math.random) {
    const pick = <T>(items: T[]) => items.splice(Math.floor(random() * items.length), 1)[0];
    const topics = descriptions.map((_, index) => index);
    // createExamples assigns publication dates in descending entry order.
    const story = ([topic, , title, , keywords]: (typeof entries)[number]) => {
        const [slug, board] = descriptions[topic];
        return { slug, title, board, tags: keywords.split(" ") };
    };
    const latest = entries.slice(0, 3).map(story);
    const pool = entries.slice(latest.length);
    const posts = topics.map((topic) => pool.filter(([board]) => board === topic));
    const canvas = (topic: number) => {
        const available = posts[topic].length ? posts[topic] : posts.find((items) => items.length)!;
        return story(pick(available));
    };
    const total = 5 + Math.floor(random() * 3);
    const count = total === 5 || (total === 6 && random() < 0.5) ? 3 : 4;
    const subjects = Array.from({ length: count }, () => pick(topics));
    // Keep panoramas in one of the wide positions.
    const coast = subjects.findIndex((topic) => descriptions[topic][0] === "weekend");
    if (coast > 1) [subjects[1], subjects[coast]] = [subjects[coast], subjects[1]];
    const stories = subjects.map(canvas);
    const remaining = descriptions.map((_, index) => index);
    const more: typeof stories = Array.from({ length: total - count }, () =>
        canvas(pick(remaining)),
    );
    // Mock only. Draw from the remaining posts so no canvas appears twice.
    const popular = (stories[0].slug === "weekend" ? [3, 1, 0, 2] : [1, 0, 2, 3]).map(canvas);
    const subscriptions = subscribedTopics.map(canvas);
    // The two smaller covers share the middle column, one above the other.
    const boards = [...descriptions];
    const outer = [18, 23];
    const inner = [10, 13];
    const staggerLeft = random() < 0.5;
    const suggestedBoards = [pick(outer), pick(inner), pick(inner), pick(outer)].map((base, i) => {
        const [slug, name, description] = pick(boards);
        return {
            slug,
            name,
            description,
            diameter: base + random() * 2,
            offset: random() * 10,
            alignStart: (i === 1) === staggerLeft,
        };
    });
    return { stories, more, groups: { popular, subscriptions, latest, suggestedBoards } };
}

export const previewTags = [...new Set(entries.flatMap((entry) => entry[4].split(" ")))].map(
    (name, i) => ({
        id: id(300 + i),
        name,
    }),
);

type Spread = ReturnType<typeof createPreviewSpread>;

export function filterPreviewSpread(spread: Spread, params: URLSearchParams): Spread | PlazaSpread {
    const interests = params.getAll("interest_id");
    const tagIds = params.getAll("tag_id");
    if (!interests.length && !tagIds.length) return spread;
    const selectedTags = previewTags
        .filter((tag) => tagIds.includes(tag.id))
        .map((tag) => tag.name);
    const matches = (topic: number) =>
        !interests.length || interests.includes(descriptions[topic][3]);
    const canvases = entries.flatMap(([topic, , title, , keywords]) => {
        const tags = keywords.split(" ");
        if (!matches(topic) || (tagIds.length && !tags.some((tag) => selectedTags.includes(tag))))
            return [];
        const [slug, board] = descriptions[topic];
        return [{ slug, title, board, tags }];
    });
    return plazaSpread(canvases);
}

export function createExamples() {
    const homes = descriptions.map(([slug, name, description, interest], i) => {
        const home = makeBoard(
            {
                slug,
                name,
                description,
                interest_ids: [interest],
                visibility: "public",
                join_policy: "open",
            },
            i + 1,
            i === 0 ? author.id : i + 2,
        );
        if (i % 2) home.membership = null;
        return home;
    });
    const tags = previewTags;
    const posts: FeedItem[] = entries.map(([b, s, title, summary, keywords], i) => {
        const { board, shelves } = homes[b];
        const shelf = shelves[s];
        return {
            board: { id: board.id, slug: board.slug, name: board.name },
            shelf: { id: shelf.id, slug: shelf.slug, name: shelf.name },
            canvas: {
                id: id(500 + i),
                board_id: board.id,
                shelf_id: shelf.id,
                author_id: board.owner_id,
                title,
                summary,
                visibility: "public",
                status: "published",
                tags: tags.filter((tag) => keywords.split(" ").includes(tag.name)),
            },
            view: "publication",
            publication_revision: 1,
            source_metadata_revision: 1,
            source_document_revision: 1,
            published_at: new Date(Date.UTC(2026, 11, 18 - i, 3)).toISOString(),
        };
    });
    for (const home of homes) {
        home.widget_data = [
            {
                id: "latest",
                type: "canvas_collection",
                items: posts.filter((post) => post.board.id === home.board.id).slice(0, 6),
            },
        ];
    }
    return { homes, tags, posts };
}
