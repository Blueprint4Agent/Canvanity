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

const boardCatalog = [
    ...descriptions,
    ["focus", "공간의 기록", "머물고 싶은 집과 공간을 모아요.", "architecture"],
    ["frame", "빛을 담는 날", "그날의 빛을 사진 한 장으로 남겨요.", "photography"],
];
const authorIds = [author.id, 3, 4, 5, 6, 7];
export const previewAuthors = new Map([
    [author.id, "서윤"],
    [3, "지호"],
    [4, "하린"],
    [5, "민재"],
]);

const subscribedTopics = [0, 3, 2];
export const previewSubscriptions = subscribedTopics.map((index) => {
    const [slug, name, description, interest] = descriptions[index];
    return { slug, name, description, interest_ids: [interest] };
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
        "비가 멎자마자 우산을 접고 통인시장 옆 골목으로 들어갔어요. 기와에 고인 물이 똑똑 떨어지는데, 마침 종이에도 한 방울이 떨어졌지 뭐예요. 닦아내려다 잉크가 번진 자리가 마음에 들어서 그대로 뒀습니다. 왼쪽 담장에 푸르스름한 얼룩이 보이시나요?",
        "서울 산책 펜드로잉",
    ],
    [
        1,
        0,
        "첫차를 타고 강릉으로",
        "아침 여섯 시에 눈을 뜬 건 얼마 만인지 모르겠어요. 기차에서 실컷 자야지 했는데 창밖 보느라 한숨도 못 잤습니다. 강릉역에 내리니 아홉 시도 안 돼서 일단 시장으로 갔어요. 줄 서서 먹는다는 감자 옹심이집 대신 바로 옆 작은 국밥집에 들어갔는데요.",
        "강릉 산책",
    ],
    [
        2,
        0,
        "을지로의 한글 간판들",
        "을지로에서 길을 잃으면 저는 위를 봅니다. 오늘은 ‘금속’의 금 자가 유난히 납작한 간판을 발견했어요. 인쇄소 사장님께 여쭤보니 예전에 옆집 아저씨가 사다리 타고 올라가 직접 쓰셨대요. 마침 두 집 건너에도 같은 모양의 글씨가 남아 있었습니다.",
        "서울 타이포그래피",
    ],
    [
        3,
        0,
        "한 문장을 오래 읽는 법",
        "지난주에 밑줄을 그은 문장을 오늘 아침에 다시 베껴 썼다. 분명 그때는 마지막 단어가 좋아서 표시해 뒀는데, 웬일인지 오늘은 중간의 짧은 쉼표에서 손이 멈췄다. 다들 이런 경험 있으세요? 다음 모임에서는 같은 문장을 두 번 읽어 보고 싶어요.",
        "필사 에세이",
    ],
    [
        0,
        0,
        "창가에 앉아 그린 오후",
        "친구가 늦는다는 연락에 창가 자리를 잡고 수첩을 폈어요. 맞은편 꽃집을 그리고 있었는데 유리창에 비친 노란 조명이 꼭 꽃들 사이에 달린 전구 같더라고요. 어디까지가 반사된 건지 궁금해서 한쪽 눈을 감고 봤다가 커피를 조금 쏟았습니다.",
        "수채화 카페",
    ],
    [
        0,
        1,
        "작은 가방에 넣는 화구",
        "매번 물통 때문에 가방이 묵직해서 이번 주엔 딱 세 가지만 챙겨 나갔어요. 물붓 하나, 안 쓰는 사탕 통에 굳힌 물감 여섯 칸, 그리고 엽서 크기 종이요. 두 시간쯤 돌아다녀 보니 오히려 아쉬웠던 건 늘 두고 다니던 집게 하나였습니다.",
        "준비물 펜드로잉",
    ],
    [
        0,
        0,
        "성수동 붉은 벽돌집",
        "첫 장은 벽돌 줄을 일일이 세다가 포기했어요. 두 번째는 주황색을 넓게 깔고 창틀 근처에만 몇 줄 그어 봤습니다. 멀리서 보면 오히려 이쪽이 그 집 같아요. 사진 오른쪽 아래, 벽을 타고 내려오는 담쟁이 그림자가 오늘 제일 오래 붙잡고 있던 부분이에요.",
        "서울 펜드로잉",
    ],
    [
        1,
        1,
        "여행 노트 한 장에 담기",
        "여행 끝나면 주머니에서 구겨진 영수증이 꼭 한 움큼씩 나오죠. 예전엔 전부 붙였다가 노트가 안 닫혀서 요즘은 그날 제일 좋았던 곳 한 장만 골라요. 뒷면엔 같이 있던 사람이 했던 말 한마디를 적습니다. 이번엔 커피값 밑에 이상한 농담이 남았네요.",
        "여행노트",
    ],
    [
        0,
        0,
        "북촌의 겨울 아침",
        "평소엔 사람이 많아서 그냥 지나치던 계단인데 아침 여덟 시에는 고양이 한 마리뿐이었어요. 장갑을 벗고 연필을 깎는 동안 저쪽 지붕으로 건너가 버렸지만요. 빈 계단이 조금 심심해서 기억나는 대로 꼬리 끝만 살짝 그려 넣었습니다.",
        "서울 산책",
    ],
    [
        2,
        1,
        "제목과 본문의 간격",
        "어제 만든 소책자를 종이로 뽑아 보니 제목이 영 딴 문단에 붙어 있는 것처럼 보였어요. 글꼴도 크기도 그대로 두고 위쪽 간격만 두 줄 늘려 봤습니다. 화면에선 거의 차이가 없었는데 접어서 책처럼 넘기니까 왜 어색했는지 바로 알겠더라고요.",
        "편집 디자인",
    ],
    [
        0,
        0,
        "한강 다리 아래의 그늘",
        "다리 밑에서 한 시간 정도 그림을 그렸습니다. 처음엔 물빛을 잡는 데만 신경을 썼는데 그사이에 그늘이 두 뼘이나 옮겨 갔어요. 결국 제일 처음 찍어 둔 사진을 보고 그림자를 칠했습니다. 자전거는 마지막에 지나가신 분의 빨간 가방이 예뻐서 넣었고요.",
        "수채화 서울",
    ],
    [
        3,
        1,
        "처음 읽는 산문집 추천",
        "친구가 출근길에 두세 정거장씩 나눠 읽을 책을 골라 달라고 했어요. 책장에서 얇은 것만 꺼내다 보니 정작 제가 버스에서 제일 많이 읽은 책은 꽤 두껍더라고요. 한 편이 두 페이지를 넘기지 않는 산문집인데 첫 장부터 웃음이 나서 먼저 소개해 봅니다.",
        "에세이 추천",
    ],
    [
        0,
        2,
        "토요일, 덕수궁 돌담길에서",
        "이번 토요일엔 대한문 앞에서 열 시에 만나요. 지난번에 다들 같은 자리에서 그린 그림을 펼쳐 봤는데 돌담 색이 전부 달랐던 게 참 좋았어요. 이번엔 한 시간쯤 각자 걷다가 정동극장 앞 벤치에서 다시 모이면 어떨까요? 연필만 들고 오셔도 됩니다.",
        "서울 모임",
    ],
    [
        1,
        2,
        "다음 여행지는 군산입니다",
        "지난번 투표에서 군산이 딱 한 표 차이로 뽑혔어요. 항구에서 출발해 오래된 창고 골목을 지나고 점심은 시장에서 먹으려고 합니다. 제가 지난봄에 갔을 때는 철길 쪽 그늘이 거의 없었는데, 근처에 잠깐 쉬어 갈 만한 단골 카페 있으시면 알려 주세요.",
        "군산 모임",
    ],
    [
        0,
        0,
        "지하철에서 3분 크로키",
        "두 정거장 남았을 때부터 타이머를 켰어요. 오늘은 제 무릎 위에 놓인 가방이랑 손만 그려 봤습니다. 열차가 흔들릴 때마다 지퍼 선이 엉뚱한 데로 튀어서 나중엔 아예 펜을 종이에서 떼지 않았어요. 세 번째 장이 제일 마음에 들어요.",
        "크로키",
    ],
    [
        3,
        2,
        "이번 달의 책을 정해요",
        "이번 달은 시집을 읽자는 의견이 많았어요. 한 권을 같이 고르기 전에 각자 아끼는 시집에서 한 편씩 가져와 낭독해 보면 어떨까요? 책 제목은 다 읽은 뒤에 공개하는 걸로요. 저는 이사할 때마다 맨 먼저 짐에서 꺼내는 작은 책을 가져갈게요.",
        "모임 시집",
    ],
    [
        0,
        0,
        "오래된 세탁소 앞에서",
        "세탁소 앞을 지나다가 흰 셔츠 소매가 파란 차양 아래서 펄럭이는 게 보여서 발을 멈췄어요. 주인아주머니가 의자까지 내주신 덕에 처음으로 앉아서 이 골목을 그렸습니다. 그림을 다 그릴 무렵엔 셔츠가 벌써 다 말라서 안으로 들어가 버렸어요.",
        "펜드로잉 산책",
    ],
    [
        2,
        2,
        "독립 서점 표지 산책",
        "어제 동네 서점에서 같은 책의 구판과 개정판을 나란히 발견했습니다. 제목이 등 쪽으로 살짝 밀리고 여백이 넓어졌을 뿐인데 전혀 다른 책처럼 보이더라고요. 사장님 허락을 받고 두 권을 펼쳐 찍어 왔어요. 여러분은 어느 쪽을 먼저 집어 드실 것 같나요?",
        "디자인 모임",
    ],
];

function publicationDate(index: number) {
    return new Date(Date.UTC(2026, 11, 18 - index, 3)).toISOString();
}

function previewStory(entry: (typeof entries)[number]) {
    const [topic, shelfIndex, title, summary, keywords] = entry;
    const [slug, board] = descriptions[topic];
    const index = entries.indexOf(entry);
    return {
        slug,
        title,
        summary,
        board,
        authorId: authorIds[topic],
        publishedAt: publicationDate(index),
        stats: { views: 182 + ((index * 347) % 2100), likes: 12 + ((index * 23) % 105) },
        shelf: shelfInfo[shelfIndex][1],
        tags: keywords.split(" "),
    };
}

// Pick one story per subject so its illustration is never repeated on a spread.
export function createPreviewSpread(random = Math.random) {
    const pick = <T>(items: T[]) => items.splice(Math.floor(random() * items.length), 1)[0];
    const topics = descriptions.map((_, index) => index);
    const latest = entries.slice(0, 3).map(previewStory);
    const pool = entries.slice(latest.length);
    const posts = topics.map((topic) => pool.filter(([board]) => board === topic));
    const canvas = (topic: number) => {
        const available = posts[topic].length ? posts[topic] : posts.find((items) => items.length)!;
        return previewStory(pick(available));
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
    const boards = [...boardCatalog];
    const staggerLeft = random() < 0.5;
    // The two tall outer slots frame four smaller covers. Vary the high side on each visit.
    const outer = [14, 17];
    const small = [6.4, 7.8];
    const middle = [9.3, 10.8];
    const slots = [pick(outer), pick(middle), pick(small), pick(small), pick(middle), pick(outer)];
    if (staggerLeft) slots.reverse();
    const suggestedBoards = slots.map((base, i) => {
        const [slug, name, description, interestId] = pick(boards);
        return {
            slug,
            name,
            description,
            interestId,
            diameter: base + random() * 1.2,
            offset: random() * 2 + ((i % 2 === 0) === staggerLeft ? 0 : 4.2),
            alignStart: (i % 2 === 1) === staggerLeft,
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
    const canvases = entries
        .filter(
            ([topic, , , , keywords]) =>
                matches(topic) &&
                (!tagIds.length || keywords.split(" ").some((tag) => selectedTags.includes(tag))),
        )
        .map(previewStory);
    return plazaSpread(canvases);
}

export function createExamples() {
    const homes = boardCatalog.map(([slug, name, description, interest], i) => {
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
            authorIds[i],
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
            published_at: publicationDate(i),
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
