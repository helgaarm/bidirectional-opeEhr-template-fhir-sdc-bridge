console.log("Node", process.versions.node.split(".")[0]);
for (const [label, parse] of Object.entries({ Number, parseFloat, "JSON.parse": JSON.parse })) {
  const results = process.argv.slice(2).map(token => {
    try {
      return parse(token);
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
      return "-";
    }
  });
  console.log(label, ...results);
}
