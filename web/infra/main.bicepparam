using './main.bicep'

param name = 'stapp-qsp-prod'
param location = 'centralus'
param sku = 'Free'
param tags = {
  project: 'qsp'
  env: 'prod'
  managedBy: 'bicep'
}
