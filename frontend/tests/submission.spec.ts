import { test, expect } from "@playwright/test";
import { btn, audit } from "./rehearse";

test("bank to dependency to evidence and mitigation",async({page:p})=>{
 await p.goto("/");
 const bank=p.getByLabel("Choose bank");
 await expect(bank.locator("option")).toHaveCount(25);
 await bank.selectOption({label:"Bank 02"});
 const service=p.getByLabel("Service → vendor");
 await service.selectOption({label:"UPI → Shared TSP C"});
 await btn(p,"Trace dependency").click();
 await expect(p.locator(".inspector")).toContainText("Shared TSP C");
 await btn(p,"Simulate selection").click();
 await btn(p,"Run simulation").click();
 await p.getByText("Source evidence",{exact:true}).click();
 await expect(p.locator(".impact strong").first()).toHaveText("12");
 await btn(p,"Compare mitigation").click();
 await expect(p).toHaveTitle(/Mitigation/);
});
