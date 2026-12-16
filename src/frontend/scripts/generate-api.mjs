import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import openapiTS, { astToString } from "openapi-typescript";
import prettier from "prettier";

const schema = new URL("../contracts/openapi.json", import.meta.url);
const provider = new URL("../../contracts/openapi.json", import.meta.url);
const source = new URL("../contracts/source.json", import.meta.url);
const output = new URL("../src/api/generated/openapi.ts", import.meta.url);
const check = process.argv.includes("--check");
const sync = process.argv.includes("--sync");
if (check && sync) throw new Error("--check와 --sync는 함께 사용할 수 없습니다.");

const config = await prettier.resolveConfig(fileURLToPath(output));
const generated = await prettier.format(astToString(await openapiTS(sync ? provider : schema)), {
    ...config,
    parser: "typescript",
});

if (sync) {
    const json = await readFile(provider, "utf8");
    const metadata = JSON.parse(await readFile(source, "utf8"));
    metadata.path = "src/contracts/openapi.json";
    metadata.ref = "same-commit";
    metadata.apiVersion = JSON.parse(json).info.version;
    const formatted = await prettier.format(json, { ...config, parser: "json" });
    const provenance = await prettier.format(JSON.stringify(metadata), {
        ...config,
        parser: "json",
    });
    await writeFile(schema, formatted);
    await writeFile(source, provenance);
}

if (check) {
    const current = await readFile(output, "utf8");
    if (current !== generated) {
        console.error(
            "Generated API types are stale. Run make api-generate and commit the result.",
        );
        process.exitCode = 1;
    } else {
        console.log("Generated API types match the pinned contract.");
    }
} else {
    await writeFile(output, generated);
    console.log("Generated API types from contracts/openapi.json.");
}
