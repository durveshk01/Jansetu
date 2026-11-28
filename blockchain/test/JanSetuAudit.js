const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("JanSetuAudit", function () {
  it("requires owner authorization and returns the recorded digest", async function () {
    const [owner, officer] = await ethers.getSigners();
    const audit = await ethers.deployContract("JanSetuAudit");
    const ref = ethers.id("fictional-case");
    const event = ethers.id("ASSIGNED");
    const hash = ethers.id("example-payload");
    await expect(audit.connect(officer).record(ref, event, hash)).to.be.revertedWith("unauthorized");
    await expect(audit.connect(officer).setAuthorized(officer.address, true)).to.be.revertedWith("owner only");
    await audit.connect(owner).setAuthorized(officer.address, true);
    await expect(audit.connect(officer).record(ref, event, hash)).to.emit(audit, "AuditRecorded");
    const entry = await audit.getEntry(0);
    expect(entry.eventHash).to.equal(hash);
    expect(entry.actor).to.equal(officer.address);
    expect(await audit.count()).to.equal(1);
    await audit.setAuthorized(officer.address, false);
    await expect(audit.connect(officer).record(ref, event, hash)).to.be.revertedWith("unauthorized");
  });
});
